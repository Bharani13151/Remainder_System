from datetime import datetime, timedelta
from db.models import Resident, Appointment, ContactPoint, ContactAttempt
from core.policy_engine import ContactPolicyEngine

def test_rolling_seven_day_limit(db_session):
    # Setup
    resident = Resident(id="res_1", name="John Doe", language="en", timezone="UTC")
    appointment = Appointment(id="app_1", resident_id="res_1", scheduled_at=datetime.utcnow(), location="Clinic", service_type="Checkup")
    cp = ContactPoint(resident_id="res_1", type="mobile", value="555-0100")
    db_session.add_all([resident, appointment, cp])
    db_session.commit()

    now = datetime.utcnow()
    
    # Add 2 attempts within the last 7 days
    att1 = ContactAttempt(resident_id="res_1", appointment_id="app_1", reminder_id=1, channel="sms", contact_point_value="555-0100", requested_at=now - timedelta(days=2))
    att2 = ContactAttempt(resident_id="res_1", appointment_id="app_1", reminder_id=2, channel="sms", contact_point_value="555-0100", requested_at=now - timedelta(days=1))
    db_session.add_all([att1, att2])
    db_session.commit()

    # Evaluate policy
    decision = ContactPolicyEngine._check_rolling_limit(db_session, resident, appointment, "sms", cp, now)
    
    # Assert
    assert decision.allowed is False
    assert decision.metadata["contacts_last_7_days"] == 2
    assert "next_eligible_at" in decision.metadata
    
def test_rolling_seven_day_limit_allowed(db_session):
    resident = Resident(id="res_2", name="Jane Doe", language="en", timezone="UTC")
    appointment = Appointment(id="app_2", resident_id="res_2", scheduled_at=datetime.utcnow(), location="Clinic", service_type="Checkup")
    cp = ContactPoint(resident_id="res_2", type="mobile", value="555-0101")
    db_session.add_all([resident, appointment, cp])
    db_session.commit()

    now = datetime.utcnow()
    
    # Add 1 attempt within the last 7 days, and 1 older than 7 days
    att1 = ContactAttempt(resident_id="res_2", appointment_id="app_2", reminder_id=1, channel="sms", contact_point_value="555-0101", requested_at=now - timedelta(days=8))
    att2 = ContactAttempt(resident_id="res_2", appointment_id="app_2", reminder_id=2, channel="sms", contact_point_value="555-0101", requested_at=now - timedelta(days=1))
    db_session.add_all([att1, att2])
    db_session.commit()

    decision = ContactPolicyEngine._check_rolling_limit(db_session, resident, appointment, "sms", cp, now)
    
    assert decision.allowed is True
    assert decision.metadata["contacts_last_7_days"] == 1
