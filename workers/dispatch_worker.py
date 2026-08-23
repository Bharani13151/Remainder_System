import json
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import Reminder, ContactAttempt
from core.state_machine import ReminderStateMachine, ReminderEvent
from core.policy_engine import ContactPolicyEngine
from core.escalation import EscalationEngine
from core.templating import TemplateService
from core.contacts import ContactModelService

DATABASE_URL = "sqlite:///reminder_system.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def process_reminder(reminder_id: int):
    """
    Queue worker task to process a scheduled reminder.
    """
    db = SessionLocal()
    try:
        reminder = db.query(Reminder).get(reminder_id)
        if not reminder or reminder.state != 'ELIGIBILITY_CHECK':
            print(f"Reminder {reminder_id} is not in ELIGIBILITY_CHECK state. Aborting.")
            return

        resident = reminder.appointment.resident
        appointment = reminder.appointment

        # 1. Determine channel via Escalation Engine
        target_channel = EscalationEngine.get_current_channel(reminder.escalation_level)

        # 2. Select the best contact point for the channel
        # A robust system would sort by priority/last success, we just pick the first capable one
        target_cp = None
        for cp in resident.contact_points:
            caps = ContactModelService.infer_capabilities(cp.type, cp.value)
            if caps.get(f"can_{target_channel}") and cp.status != 'SUSPECTED_STALE':
                target_cp = cp
                break
        
        if not target_cp:
            # Structurally cannot send via this channel, skip policy engine and fail to escalate
            ReminderStateMachine.transition(db, reminder, ReminderEvent.PROVIDER_FAILED, "No capable contact point found")
            EscalationEngine.escalate(db, reminder, f"No contact point for {target_channel}")
            return

        # 3. Invoke Central Policy Engine
        decision = ContactPolicyEngine.evaluate(db, resident, appointment, target_channel, target_cp)

        if not decision.allowed:
            ReminderStateMachine.transition(db, reminder, ReminderEvent.POLICY_DENIED, decision.reason)
            # If blocked by policy (like quiet hours), the policy engine gave us a next_eligible_at in metadata
            # We should snooze it until then, or escalate if it was a hard block (like opt-out).
            # For simplicity, if it's quiet hours, snooze it. If it's opt-out, escalate.
            if "Quiet hours" in decision.reason and decision.metadata.get("next_eligible_at"):
                reminder.next_attempt_at = datetime.fromisoformat(decision.metadata["next_eligible_at"])
                ReminderStateMachine.transition(db, reminder, ReminderEvent.USER_SNOOZED, "Quiet hours active")
            else:
                EscalationEngine.escalate(db, reminder, f"Policy Denied: {decision.reason}")
            db.commit()
            return

        # 4. Policy Approved, Transition to WAITING -> CONTACT_ATTEMPTED
        ReminderStateMachine.transition(db, reminder, ReminderEvent.POLICY_APPROVED)
        ReminderStateMachine.transition(db, reminder, ReminderEvent.WORKER_PICKED_UP)

        # 5. Resolve Template
        template_result = TemplateService.resolve_template(
            db, 
            template_key="appointment_reminder", 
            resident=resident, 
            name=resident.name, 
            time=appointment.scheduled_at.strftime("%H:%M")
        )

        attempt = ContactAttempt(
            resident_id=resident.id,
            appointment_id=appointment.id,
            reminder_id=reminder.id,
            decision_id=decision.id,
            channel=target_channel,
            contact_point_value=target_cp.value,
            requested_at=datetime.utcnow(),
            provider_status="PENDING",
            requested_language=template_result.requested_language,
            selected_language=template_result.selected_language,
            language_fallback_used=template_result.fallback_used
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)

        # 7. Dispatch to mock channel adapters (Masked proxy)
        from adapters.channel_adapter import ChannelAdapter
        from core.vault import VaultService
        
        # Tokenize the PII so the adapter/proxy layer never leaks it back into core logging accidentally
        contact_token = VaultService.tokenize(target_cp.value)
        result = ChannelAdapter.send(target_channel, contact_token, template_result.content, reminder.escalation_level + 1)
        
        attempt.provider_status = result['status']
        attempt.failure_reason = result.get('detail', '')
        
        # Update contact point health based on provider response
        ContactModelService.record_delivery_outcome(target_cp, result['status'], result.get('detail', ''))
        
        if result['status'] == 'failed':
            ReminderStateMachine.transition(db, reminder, ReminderEvent.PROVIDER_FAILED, attempt.failure_reason)
            EscalationEngine.escalate(db, reminder, f"Provider failed: {attempt.failure_reason}")
        else:
            # Delivered or Answered. Wait for response or timeout.
            pass
            
        db.commit()

    except Exception as e:
        print(f"Error processing reminder {reminder_id}: {e}")
        db.rollback()
    finally:
        db.close()
