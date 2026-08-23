import time
from fastapi import APIRouter, Depends, HTTPException, Security, Request
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from collections import defaultdict

from db.models import Resident, ContactPoint, ContactAttempt, Reminder, Appointment
from core.state_machine import ReminderStateMachine, ReminderEvent

DATABASE_URL = "sqlite:///reminder_system.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 1. Authentication (Provider Signature)
api_key_header = APIKeyHeader(name="X-Provider-Signature", auto_error=True)

def verify_provider_signature(api_key: str = Security(api_key_header)):
    # In production, verify HMAC signature of payload. For this challenge, simple token match.
    if api_key != "mock_provider_secret_999":
        raise HTTPException(status_code=403, detail="Invalid provider signature")
    return api_key

# 2. Rate Limiting (In-memory token bucket / window limit for challenge)
class RateLimiter:
    def __init__(self, limit: int, window: int):
        self.limit = limit
        self.window = window
        self.clients = defaultdict(list)

    def is_allowed(self, client_id: str) -> bool:
        current_time = time.time()
        # Clean up old timestamps
        self.clients[client_id] = [t for t in self.clients[client_id] if current_time - t < self.window]
        if len(self.clients[client_id]) >= self.limit:
            return False
        self.clients[client_id].append(current_time)
        return True

# 100 requests per 60 seconds per IP
webhook_rate_limiter = RateLimiter(limit=100, window=60)

def rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    if not webhook_rate_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

# 3. Strict Input Validation via Pydantic
class WebhookPayload(BaseModel):
    contact_point_value: str = Field(..., min_length=3, max_length=100)
    channel: str = Field(..., pattern="^(sms|voice|email)$")
    message: str = Field(..., max_length=500)

@router.post("/webhook", dependencies=[Depends(rate_limit), Depends(verify_provider_signature)])
def handle_provider_webhook(payload: WebhookPayload, db: Session = Depends(get_db)):
    """
    Simulates a webhook receiving a reply from a resident.
    Secured with Rate Limiting, Strict Input Validation, and Signature Verification.
    """
    msg = payload.message.strip().lower()
    
    attempt = db.query(ContactAttempt).filter(
        ContactAttempt.contact_point_value == payload.contact_point_value,
        ContactAttempt.channel == payload.channel
    ).order_by(ContactAttempt.requested_at.desc()).first()
    
    if not attempt:
        raise HTTPException(status_code=404, detail="No matching outbound contact attempt found.")

    reminder = attempt.reminder
    resident = db.query(Resident).get(attempt.resident_id)

    try:
        if msg == "stop":
            setattr(resident, f"{payload.channel}_optout", True)
            db.add(resident)
            
            if reminder.state == 'CONTACT_ATTEMPTED':
                ReminderStateMachine.transition(db, reminder, ReminderEvent.USER_STOPPED, "Resident replied STOP")
        
        elif msg == "confirm":
            all_reminders = db.query(Reminder).filter(Reminder.appointment_id == reminder.appointment_id).all()
            for r in all_reminders:
                if r.state not in ['ACKNOWLEDGED', 'COMPLETED', 'STOPPED', 'EXPIRED']:
                    ReminderStateMachine.transition(db, r, ReminderEvent.USER_ACKNOWLEDGED, "Resident confirmed appointment via webhook")
        
        elif msg == "cancel":
            all_reminders = db.query(Reminder).filter(Reminder.appointment_id == reminder.appointment_id).all()
            for r in all_reminders:
                if r.state not in ['ACKNOWLEDGED', 'COMPLETED', 'STOPPED', 'EXPIRED']:
                    ReminderStateMachine.transition(db, r, ReminderEvent.USER_STOPPED, "Resident cancelled appointment")
            
            appointment = db.query(Appointment).get(reminder.appointment_id)
            if appointment:
                appointment.status = 'Cancelled'
                db.add(appointment)
                
        db.commit()
        return {"status": "success", "processed_intent": msg}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
