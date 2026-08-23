import uuid
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import Appointment, Reminder, Resident
from core.state_machine import ReminderStateMachine, ReminderEvent

DATABASE_URL = "sqlite:///reminder_system.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

router = APIRouter()

# Internal API Authentication
api_key_header = APIKeyHeader(name="X-Api-Key", auto_error=True)

def verify_internal_api_key(api_key: str = Security(api_key_header)):
    if api_key != "internal_admin_secret_123":
        raise HTTPException(status_code=403, detail="Forbidden")
    return api_key

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class AppointmentCreate(BaseModel):
    resident_id: str = Field(..., min_length=1)
    scheduled_at: str
    location: str = Field(..., min_length=2, max_length=200)
    service_type: str = Field(..., min_length=2, max_length=100)
    reminder_lead_time_hours: int = Field(24, ge=1, le=168)  # max 1 week

    @field_validator('scheduled_at')
    def validate_iso_date(cls, v):
        try:
            datetime.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError("Must be a valid ISO 8601 datetime string")

class AppointmentUpdate(BaseModel):
    scheduled_at: str
    location: str = Field(..., min_length=2, max_length=200)

    @field_validator('scheduled_at')
    def validate_iso_date(cls, v):
        try:
            datetime.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError("Must be a valid ISO 8601 datetime string")

@router.post("/appointments", dependencies=[Depends(verify_internal_api_key)])
def create_appointment(payload: AppointmentCreate, db: Session = Depends(get_db)):
    """Creates a new appointment and schedules the initial reminder."""
    resident = db.query(Resident).get(payload.resident_id)
    if not resident:
        raise HTTPException(status_code=404, detail="Resident not found")
        
    sched_dt = datetime.fromisoformat(payload.scheduled_at)
    
    appointment_id = str(uuid.uuid4())
    appointment = Appointment(
        id=appointment_id,
        resident_id=resident.id,
        scheduled_at=sched_dt,
        location=payload.location,
        service_type=payload.service_type,
        status="Booked"
    )
    db.add(appointment)
    
    # Create the associated reminder
    reminder = Reminder(
        appointment_id=appointment_id,
        state='SCHEDULED',
        escalation_level=0,
        next_attempt_at=sched_dt - timedelta(hours=payload.reminder_lead_time_hours)
    )
    db.add(reminder)
    db.commit()
    
    return {"status": "success", "appointment_id": appointment_id}

@router.put("/appointments/{appointment_id}", dependencies=[Depends(verify_internal_api_key)])
def update_appointment(appointment_id: str, payload: AppointmentUpdate, db: Session = Depends(get_db)):
    """Updates an appointment and reschedules active reminders."""
    appointment = db.query(Appointment).get(appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    new_sched_dt = datetime.fromisoformat(payload.scheduled_at)
    time_shift = new_sched_dt - appointment.scheduled_at
    
    appointment.scheduled_at = new_sched_dt
    appointment.location = payload.location
    db.add(appointment)
    
    active_reminders = db.query(Reminder).filter(
        Reminder.appointment_id == appointment_id,
        Reminder.state.in_(['SCHEDULED', 'SNOOZED', 'WAITING'])
    ).all()
    
    for r in active_reminders:
        r.next_attempt_at = r.next_attempt_at + time_shift
        
    db.commit()
    return {"status": "success", "message": "Appointment updated"}

@router.delete("/appointments/{appointment_id}", dependencies=[Depends(verify_internal_api_key)])
def cancel_appointment(appointment_id: str, db: Session = Depends(get_db)):
    """Cancels an appointment and halts all associated reminders."""
    appointment = db.query(Appointment).get(appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    appointment.status = "Cancelled"
    db.add(appointment)
    
    # Transition all active reminders to STOPPED
    active_reminders = db.query(Reminder).filter(
        Reminder.appointment_id == appointment_id,
        Reminder.state.not_in(['ACKNOWLEDGED', 'STOPPED', 'COMPLETED', 'EXPIRED'])
    ).all()
    
    for r in active_reminders:
        ReminderStateMachine.transition(db, r, ReminderEvent.USER_STOPPED, "Appointment was cancelled via API")
        
    db.commit()
    return {"status": "success", "message": "Appointment cancelled and reminders stopped"}
