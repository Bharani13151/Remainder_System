from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, 
    JSON, Enum, Text
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Resident(Base):
    __tablename__ = 'residents'
    
    id = Column(String, primary_key=True)  # Using external ID (e.g. RS-4000)
    name = Column(String, nullable=False)
    language = Column(String, default='en')
    timezone = Column(String, default='UTC')
    sms_optout = Column(Boolean, default=False)
    voice_optout = Column(Boolean, default=False)
    email_optout = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    contact_points = relationship("ContactPoint", back_populates="resident")
    appointments = relationship("Appointment", back_populates="resident")

class ContactPoint(Base):
    __tablename__ = 'contact_points'

    id = Column(Integer, primary_key=True, autoincrement=True)
    resident_id = Column(String, ForeignKey('residents.id'))
    type = Column(String, nullable=False)  # 'mobile', 'landline', 'email'
    value = Column(String, nullable=False)
    can_sms = Column(Boolean, default=False)
    can_voice = Column(Boolean, default=False)
    status = Column(String, default='ACTIVE')  # ACTIVE, SUSPECTED_STALE
    last_verified_at = Column(DateTime)
    consecutive_failures = Column(Integer, default=0)

    resident = relationship("Resident", back_populates="contact_points")

class Appointment(Base):
    __tablename__ = 'appointments'

    id = Column(String, primary_key=True)
    resident_id = Column(String, ForeignKey('residents.id'))
    scheduled_at = Column(DateTime, nullable=False)
    location = Column(String)
    service_type = Column(String)
    status = Column(String, default='Booked')

    resident = relationship("Resident", back_populates="appointments")
    reminders = relationship("Reminder", back_populates="appointment")

class Reminder(Base):
    __tablename__ = 'reminders'

    id = Column(Integer, primary_key=True, autoincrement=True)
    appointment_id = Column(String, ForeignKey('appointments.id'))
    state = Column(String, default='SCHEDULED')  # SCHEDULED, WAITING, CONTACT_ATTEMPTED...
    escalation_level = Column(Integer, default=0)
    next_attempt_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    appointment = relationship("Appointment", back_populates="reminders")
    attempts = relationship("ContactAttempt", back_populates="reminder")

class ContactDecision(Base):
    __tablename__ = 'contact_decisions'

    id = Column(Integer, primary_key=True, autoincrement=True)
    resident_id = Column(String, ForeignKey('residents.id'))
    appointment_id = Column(String, ForeignKey('appointments.id'))
    channel = Column(String)
    allowed = Column(Boolean)
    reason = Column(String)
    policy_version = Column(String)
    contacts_last_7_days = Column(Integer)
    decision_timestamp = Column(DateTime, default=datetime.utcnow)

class ContactAttempt(Base):
    __tablename__ = 'contact_attempts'

    id = Column(Integer, primary_key=True, autoincrement=True)
    resident_id = Column(String, ForeignKey('residents.id'))
    appointment_id = Column(String, ForeignKey('appointments.id'))
    reminder_id = Column(Integer, ForeignKey('reminders.id'))
    decision_id = Column(Integer, ForeignKey('contact_decisions.id'))
    channel = Column(String)
    contact_point_value = Column(String)
    requested_at = Column(DateTime, default=datetime.utcnow)
    provider_status = Column(String)
    failure_reason = Column(String)
    requested_language = Column(String)
    selected_language = Column(String)
    language_fallback_used = Column(Boolean, default=False)

    reminder = relationship("Reminder", back_populates="attempts")

class NotificationTemplate(Base):
    __tablename__ = 'notification_templates'

    id = Column(Integer, primary_key=True, autoincrement=True)
    template_key = Column(String, nullable=False)
    language = Column(String, nullable=False)
    content = Column(Text, nullable=False)

class ReminderTransitionLog(Base):
    __tablename__ = 'reminder_transition_logs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    reminder_id = Column(Integer, ForeignKey('reminders.id'))
    previous_state = Column(String)
    new_state = Column(String, nullable=False)
    event = Column(String)
    reason = Column(String)
    transitioned_at = Column(DateTime, default=datetime.utcnow)

