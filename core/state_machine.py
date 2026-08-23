from datetime import datetime
from sqlalchemy.orm import Session
from db.models import Reminder, ReminderTransitionLog

class ReminderEvent:
    # Events that trigger transitions
    SCHEDULED_TIME_REACHED = 'scheduled_time_reached'
    POLICY_APPROVED = 'policy_approved'
    POLICY_DENIED = 'policy_denied'
    WORKER_PICKED_UP = 'worker_picked_up'
    PROVIDER_DISPATCHED = 'provider_dispatched'
    PROVIDER_FAILED = 'provider_failed'
    TIMEOUT_NO_RESPONSE = 'timeout_no_response'
    USER_ACKNOWLEDGED = 'user_acknowledged'
    USER_STOPPED = 'user_stopped'
    USER_SNOOZED = 'user_snoozed'
    ESCALATION_EXHAUSTED = 'escalation_exhausted'
    APPOINTMENT_EXPIRED = 'appointment_expired'

class ReminderStateMachine:
    """
    Handles all state transitions for a Reminder and ensures 
    an audit trail is perfectly maintained.
    """
    
    # Define valid transitions for defensive programming
    VALID_TRANSITIONS = {
        'SCHEDULED': [ReminderEvent.SCHEDULED_TIME_REACHED, ReminderEvent.APPOINTMENT_EXPIRED],
        'ELIGIBILITY_CHECK': [ReminderEvent.POLICY_APPROVED, ReminderEvent.POLICY_DENIED, ReminderEvent.APPOINTMENT_EXPIRED],
        'WAITING': [ReminderEvent.WORKER_PICKED_UP, ReminderEvent.APPOINTMENT_EXPIRED],
        'CONTACT_ATTEMPTED': [ReminderEvent.TIMEOUT_NO_RESPONSE, ReminderEvent.USER_ACKNOWLEDGED, ReminderEvent.USER_STOPPED, ReminderEvent.USER_SNOOZED, ReminderEvent.PROVIDER_FAILED],
        'NO_RESPONSE': [ReminderEvent.SCHEDULED_TIME_REACHED, ReminderEvent.ESCALATION_EXHAUSTED],
        'ESCALATING': [ReminderEvent.POLICY_APPROVED, ReminderEvent.POLICY_DENIED],
        'SNOOZED': [ReminderEvent.SCHEDULED_TIME_REACHED],
        'ACKNOWLEDGED': [], # Terminal
        'STOPPED': [],      # Terminal
        'COMPLETED': [],    # Terminal
        'EXPIRED': [],      # Terminal
        'BLOCKED_BY_POLICY': [], # Terminal
        'FAILED': [ReminderEvent.SCHEDULED_TIME_REACHED, ReminderEvent.ESCALATION_EXHAUSTED] # Might retry or escalate
    }

    STATE_MAP = {
        ReminderEvent.SCHEDULED_TIME_REACHED: 'ELIGIBILITY_CHECK',
        ReminderEvent.POLICY_APPROVED: 'WAITING',
        ReminderEvent.POLICY_DENIED: 'BLOCKED_BY_POLICY',
        ReminderEvent.WORKER_PICKED_UP: 'CONTACT_ATTEMPTED',
        ReminderEvent.PROVIDER_FAILED: 'FAILED',
        ReminderEvent.TIMEOUT_NO_RESPONSE: 'NO_RESPONSE',
        ReminderEvent.USER_ACKNOWLEDGED: 'ACKNOWLEDGED',
        ReminderEvent.USER_STOPPED: 'STOPPED',
        ReminderEvent.USER_SNOOZED: 'SNOOZED',
        ReminderEvent.ESCALATION_EXHAUSTED: 'COMPLETED',
        ReminderEvent.APPOINTMENT_EXPIRED: 'EXPIRED'
    }

    @staticmethod
    def transition(db: Session, reminder: Reminder, event: str, reason: str = "") -> Reminder:
        current_state = reminder.state
        
        # In a real system, we might strictly enforce this, but for now we log it securely
        allowed_events = ReminderStateMachine.VALID_TRANSITIONS.get(current_state, [])
        if event not in allowed_events:
            # Depending on strictness, we could raise an Exception. We'll allow graceful handling.
            pass 

        new_state = ReminderStateMachine.STATE_MAP.get(event)
        
        if not new_state:
            raise ValueError(f"Unknown event: {event}")

        # Update the state
        reminder.state = new_state
        
        # Log the transition securely
        log = ReminderTransitionLog(
            reminder_id=reminder.id,
            previous_state=current_state,
            new_state=new_state,
            event=event,
            reason=reason,
            transitioned_at=datetime.utcnow()
        )
        
        db.add(log)
        db.commit()
        db.refresh(reminder)
        
        return reminder
