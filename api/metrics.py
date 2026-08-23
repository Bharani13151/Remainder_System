from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

from db.models import Resident, ContactAttempt, Appointment, Reminder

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

@router.get("/metrics")
def get_system_metrics(db: Session = Depends(get_db)):
    """
    Returns real-time system metrics directly from the database.
    """
    # 1. Language fallback statistics
    # Count how many attempts fell back to English
    fallback_counts = db.query(
        ContactAttempt.requested_language,
        func.count(ContactAttempt.id).label('count')
    ).filter(
        ContactAttempt.language_fallback_used == True
    ).group_by(ContactAttempt.requested_language).all()
    
    total_fallbacks = sum(count for _, count in fallback_counts)

    # 2. Opt-out rates
    total_residents = db.query(Resident).count() or 1 # Avoid division by zero
    
    sms_optouts = db.query(Resident).filter(Resident.sms_optout == True).count()
    voice_optouts = db.query(Resident).filter(Resident.voice_optout == True).count()
    email_optouts = db.query(Resident).filter(Resident.email_optout == True).count()

    opt_out_metrics = {
        "sms": {"count": sms_optouts, "rate": round(sms_optouts / total_residents, 4)},
        "voice": {"count": voice_optouts, "rate": round(voice_optouts / total_residents, 4)},
        "email": {"count": email_optouts, "rate": round(email_optouts / total_residents, 4)},
        "total_residents": total_residents
    }

    # 3. Channel failure rates
    channel_stats_raw = db.query(
        ContactAttempt.channel,
        ContactAttempt.provider_status,
        func.count(ContactAttempt.id).label('count')
    ).group_by(ContactAttempt.channel, ContactAttempt.provider_status).all()

    channel_stats = {}
    for channel, status, count in channel_stats_raw:
        if channel not in channel_stats:
            channel_stats[channel] = {'total': 0, 'failed': 0}
        
        channel_stats[channel]['total'] += count
        if status == 'failed':
            channel_stats[channel]['failed'] += count

    failure_rates = {}
    for channel, stats in channel_stats.items():
        rate = stats['failed'] / stats['total'] if stats['total'] > 0 else 0
        failure_rates[channel] = {
            "total_attempts": stats['total'],
            "failed_attempts": stats['failed'],
            "failure_rate": round(rate, 4)
        }

    # 4. System Success Metrics
    # Success is defined as an appointment having at least one reminder 
    # that reached the 'ACKNOWLEDGED' state (via webhook reply).
    total_appointments = db.query(Appointment).count()
    
    # Count unique appointments that have an ACKNOWLEDGED reminder
    successful_appointments = db.query(Reminder.appointment_id).filter(
        Reminder.state == 'ACKNOWLEDGED'
    ).distinct().count()
    
    success_rate = successful_appointments / total_appointments if total_appointments > 0 else 0

    return {
        "success_metrics": {
            "definition": "Resident explicitly acknowledges the reminder (e.g. replies CONFIRM), moving reminder state to ACKNOWLEDGED.",
            "total_appointments": total_appointments,
            "successful_appointments": successful_appointments,
            "system_success_rate": round(success_rate, 4)
        },
        "language_fallback": {
            "total_fallbacks": total_fallbacks,
            "by_requested_language": {lang: count for lang, count in fallback_counts}
        },
        "opt_outs": opt_out_metrics,
        "channel_failures": failure_rates
    }
