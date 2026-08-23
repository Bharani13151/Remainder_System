from datetime import datetime
from db.models import Resident, Appointment, Reminder, ContactAttempt
from api.webhooks import handle_provider_webhook, WebhookPayload

def test_adaptive_stopping(db_session):
    resident = Resident(id="res_1", name="John", language="en", timezone="UTC")
    appointment = Appointment(id="app_1", resident_id="res_1", scheduled_at=datetime.utcnow(), location="Clinic", service_type="Test")
    db_session.add_all([resident, appointment])
    db_session.commit()

    # Create multiple reminders for the exact same appointment
    r1 = Reminder(id=1, appointment_id="app_1", state="CONTACT_ATTEMPTED", escalation_level=1)
    r2 = Reminder(id=2, appointment_id="app_1", state="SCHEDULED", escalation_level=0)
    db_session.add_all([r1, r2])
    db_session.commit()

    # The active reminder just got dispatched via sms
    attempt = ContactAttempt(
        resident_id="res_1", 
        appointment_id="app_1", 
        reminder_id=1, 
        channel="sms", 
        contact_point_value="555-1234",
        provider_status="delivered"
    )
    db_session.add(attempt)
    db_session.commit()

    # Send webhook confirming the appointment
    payload = WebhookPayload(
        contact_point_value="555-1234",
        channel="sms",
        message="Confirm"
    )
    response = handle_provider_webhook(payload=payload, db=db_session)
    assert response["status"] == "success"

    # Assert adaptive stopping triggered correctly for ALL reminders
    db_session.refresh(r1)
    db_session.refresh(r2)
    assert r1.state == "ACKNOWLEDGED"
    assert r2.state == "ACKNOWLEDGED"
