import urllib.request
import urllib.error
import json
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.models import Resident, ContactPoint, NotificationTemplate

DATABASE_URL = "sqlite:///reminder_system.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def seed_resident():
    db = SessionLocal()
    try:
        resident = db.query(Resident).filter(Resident.id == "RS-MOCK-001").first()
        if not resident:
            resident = Resident(id="RS-MOCK-001", name="Mock Test User", language="en", timezone="UTC")
            db.add(resident)
            
            cp = ContactPoint(resident_id="RS-MOCK-001", type="mobile", value="555-0150")
            db.add(cp)
            
            # Seed mock template for Blood Test
            template = NotificationTemplate(template_key="appt_reminder", language="en", content="Reminder: Your Blood Test is scheduled.")
            db.add(template)
            
            db.commit()
            print("Successfully seeded Mock Resident (RS-MOCK-001) with Mobile: 555-0150 and Templates!")
    finally:
        db.close()

def book_appointment():
    appointment_time = datetime.utcnow() + timedelta(hours=24)
    url = "http://127.0.0.1:8000/appointments"
    headers = {
        "X-Api-Key": "internal_admin_secret_123",
        "Content-Type": "application/json"
    }
    payload = {
        "resident_id": "RS-MOCK-001",
        "scheduled_at": appointment_time.isoformat(),
        "location": "Central Clinic",
        "service_type": "Blood Test",
        "reminder_lead_time_hours": 24
    }
    
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req) as response:
            res_body = response.read().decode('utf-8')
            print(f"Successfully booked appointment! API Response: {res_body}")
            print("\n--> The Scheduler should pick this up within 10 seconds! Check the main server logs!")
    except urllib.error.HTTPError as e:
        print(f"Failed to book appointment: {e.read().decode('utf-8')}")

if __name__ == "__main__":
    seed_resident()
    book_appointment()
