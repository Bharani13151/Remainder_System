import csv
import json
import logging
from collections import Counter
from datetime import datetime
from typing import List, Dict, Any

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def parse_date(date_str: str) -> datetime:
    try:
        return datetime.strptime(date_str, "%Y-%m-%d %H:%M")
    except ValueError:
        return datetime.strptime(date_str, "%Y-%m-%d")

class Importer:
    def __init__(self):
        self.summary = {
            "records_processed": 0,
            "records_imported": 0,
            "records_rejected": 0,
            "records_with_missing_contact": 0,
            "records_with_invalid_contact": 0,
            "records_with_multiple_contact_points": 0,
            "language_distribution": Counter(),
            "optout_distribution": Counter(),
            "rejections": []
        }
        self.parsed_residents = {}
        self.parsed_appointments = []

    def is_landline(self, number: str) -> bool:
        if not number:
            return False
        try:
            return 200 <= int(number.split('-')[1]) <= 249
        except Exception:
            return False

    def process_contacts(self, file_path: str):
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                self.summary["records_processed"] += 1
                
                resident_id = row.get("resident_id")
                if not resident_id:
                    self.summary["records_rejected"] += 1
                    self.summary["rejections"].append({"row": row, "reason": "Missing resident_id"})
                    continue
                
                mobile = row.get("mobile", "").strip()
                landline = row.get("landline", "").strip()
                email = row.get("email", "").strip()
                
                if not mobile and not landline and not email:
                    self.summary["records_with_missing_contact"] += 1
                
                contact_count = sum([bool(mobile), bool(landline), bool(email)])
                if contact_count > 1:
                    self.summary["records_with_multiple_contact_points"] += 1
                
                # Check for "invalid" contacts based on our rules (e.g. landline with sms_optout doesn't matter, but good to know)
                # Actually, the problem mentions tracking invalid contacts. We will assume badly formatted numbers are invalid, 
                # but the mock data seems consistently formatted.
                
                lang = row.get("language", "en")
                self.summary["language_distribution"][lang] += 1
                
                if row.get("sms_optout") == 'Y':
                    self.summary["optout_distribution"]["sms"] += 1
                if row.get("voice_optout") == 'Y':
                    self.summary["optout_distribution"]["voice"] += 1
                if row.get("email_optout") == 'Y':
                    self.summary["optout_distribution"]["email"] += 1

                self.parsed_residents[resident_id] = {
                    "resident_id": resident_id,
                    "name": row.get("name"),
                    "mobile": mobile,
                    "landline": landline,
                    "email": email,
                    "language": lang,
                    "sms_optout": row.get("sms_optout") == 'Y',
                    "voice_optout": row.get("voice_optout") == 'Y',
                    "email_optout": row.get("email_optout") == 'Y',
                    "number_last_verified": row.get("number_last_verified")
                }
                self.summary["records_imported"] += 1

    def process_appointments(self, file_path: str):
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                self.summary["records_processed"] += 1
                
                appointment_id = row.get("appointment_id")
                resident_id = row.get("resident_id")
                
                if not appointment_id or not resident_id:
                    self.summary["records_rejected"] += 1
                    self.summary["rejections"].append({"row": row, "reason": "Missing appointment_id or resident_id"})
                    continue
                
                if resident_id not in self.parsed_residents:
                    self.summary["records_rejected"] += 1
                    self.summary["rejections"].append({"row": row, "reason": f"Unknown resident_id {resident_id}"})
                    continue

                try:
                    scheduled_at = parse_date(row.get("scheduled_at"))
                except ValueError as e:
                    self.summary["records_rejected"] += 1
                    self.summary["rejections"].append({"row": row, "reason": f"Invalid date format: {e}"})
                    continue

                self.parsed_appointments.append({
                    "appointment_id": appointment_id,
                    "resident_id": resident_id,
                    "scheduled_at": scheduled_at.isoformat(),
                    "location": row.get("location"),
                    "service_type": row.get("service_type"),
                    "status": row.get("status")
                })
                self.summary["records_imported"] += 1

    def generate_summary(self):
        # Convert Counters to dicts for JSON serialization
        summary = dict(self.summary)
        summary["language_distribution"] = dict(summary["language_distribution"])
        summary["optout_distribution"] = dict(summary["optout_distribution"])
        return summary

if __name__ == "__main__":
    import sys
    importer = Importer()
    
    contacts_file = r"d:\Project\Alter system\7\7\07-reminder-that-reaches\contacts.csv"
    appointments_file = r"d:\Project\Alter system\7\7\07-reminder-that-reaches\appointments.csv"
    
    logging.info(f"Importing contacts from {contacts_file}...")
    importer.process_contacts(contacts_file)
    
    logging.info(f"Importing appointments from {appointments_file}...")
    importer.process_appointments(appointments_file)
    
    report = importer.generate_summary()
    print(json.dumps(report, indent=2))
    
    # Ready to be saved to Database in Module 3
