from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import Reminder, ReminderTransitionLog, ContactAttempt, ContactDecision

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

@router.get("/audit/reminder/{reminder_id}")
def get_reminder_audit_trail(reminder_id: int, db: Session = Depends(get_db)):
    """
    Returns the complete auditable lifecycle of a specific reminder, 
    including every state transition and every policy decision.
    """
    reminder = db.query(Reminder).get(reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    # Fetch all state transitions
    transitions = db.query(ReminderTransitionLog).filter(
        ReminderTransitionLog.reminder_id == reminder_id
    ).order_by(ReminderTransitionLog.transitioned_at.asc()).all()

    # Fetch all contact attempts
    attempts = db.query(ContactAttempt).filter(
        ContactAttempt.reminder_id == reminder_id
    ).order_by(ContactAttempt.requested_at.asc()).all()

    # For each attempt, fetch the associated policy decision
    attempts_data = []
    for att in attempts:
        decision = db.query(ContactDecision).get(att.decision_id) if att.decision_id else None
        
        attempts_data.append({
            "attempt_id": att.id,
            "channel": att.channel,
            "contact_point": att.contact_point_value,
            "requested_at": att.requested_at.isoformat(),
            "provider_status": att.provider_status,
            "failure_reason": att.failure_reason,
            "policy_decision": {
                "allowed": decision.allowed if decision else None,
                "reason": decision.reason if decision else None,
                "policy_version": decision.policy_version if decision else None,
                "contacts_last_7_days": decision.contacts_last_7_days if decision else None,
                "decision_timestamp": decision.decision_timestamp.isoformat() if decision else None
            } if decision else None
        })

    transitions_data = [{
        "previous_state": t.previous_state,
        "new_state": t.new_state,
        "event": t.event,
        "reason": t.reason,
        "transitioned_at": t.transitioned_at.isoformat()
    } for t in transitions]

    return {
        "reminder_id": reminder.id,
        "appointment_id": reminder.appointment_id,
        "current_state": reminder.state,
        "escalation_level": reminder.escalation_level,
        "state_transitions": transitions_data,
        "contact_attempts": attempts_data
    }
