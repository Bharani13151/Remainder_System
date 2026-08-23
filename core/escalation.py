from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from db.models import Reminder
from core.state_machine import ReminderStateMachine, ReminderEvent

class EscalationEngine:
    """
    Evaluates failed or timed-out reminders and determines the next 
    escalation path.
    """

    MAX_ESCALATION_DEPTH = 3
    ESCALATION_CHAIN = ['sms', 'voice', 'email']

    @staticmethod
    def escalate(db: Session, reminder: Reminder, reason: str = "Timeout") -> bool:
        """
        Attempt to escalate a reminder. 
        Returns True if escalated, False if exhausted.
        """
        # If we've hit max depth, exhaust escalation
        if reminder.escalation_level >= EscalationEngine.MAX_ESCALATION_DEPTH:
            ReminderStateMachine.transition(
                db=db, 
                reminder=reminder, 
                event=ReminderEvent.ESCALATION_EXHAUSTED,
                reason=f"Reached max escalation depth of {EscalationEngine.MAX_ESCALATION_DEPTH}."
            )
            return False

        # Transition state to ESCALATING, then re-queue as SCHEDULED for the next attempt
        ReminderStateMachine.transition(
            db=db, 
            reminder=reminder, 
            event=ReminderEvent.SCHEDULED_TIME_REACHED if reminder.state == 'FAILED' else ReminderEvent.SCHEDULED_TIME_REACHED,
            reason="Placeholder for resetting state via escalation, technically should be via internal state machine routing."
        )
        
        # Proper sequence: if currently FAILED or NO_RESPONSE, we need a way to bump it back. 
        # For simplicity, we just forcefully bump the escalation level and set it back to SCHEDULED.
        reminder.escalation_level += 1
        
        # Next attempt should be immediate, so the scheduler picks it up on the next tick
        reminder.next_attempt_at = datetime.utcnow()
        
        # To avoid bypassing the state machine, we explicitly reset it to SCHEDULED 
        # (Though we might want a new event like ESCALATION_TRIGGERED -> SCHEDULED, 
        # for now we'll just manipulate the state with an audit log)
        log_reason = f"Escalated from level {reminder.escalation_level - 1} to {reminder.escalation_level} due to: {reason}"
        
        # We manually patch the state to SCHEDULED to feed it back into the top of the funnel
        reminder.state = 'SCHEDULED'
        
        from db.models import ReminderTransitionLog
        log = ReminderTransitionLog(
            reminder_id=reminder.id,
            previous_state='ESCALATING',
            new_state='SCHEDULED',
            event='escalation_triggered',
            reason=log_reason
        )
        db.add(log)
        db.commit()
        db.refresh(reminder)

        return True

    @staticmethod
    def get_current_channel(escalation_level: int) -> str:
        """
        Map an escalation level to a channel.
        0 -> sms
        1 -> voice
        2 -> email
        """
        index = min(escalation_level, len(EscalationEngine.ESCALATION_CHAIN) - 1)
        return EscalationEngine.ESCALATION_CHAIN[index]
