import time
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from concurrent.futures import ThreadPoolExecutor

from db.models import Reminder, Appointment
from core.state_machine import ReminderStateMachine, ReminderEvent
from workers.dispatch_worker import process_reminder

DATABASE_URL = "sqlite:///reminder_system.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Use an in-memory thread pool to simulate a local worker queue without needing Redis
executor = ThreadPoolExecutor(max_workers=5)

def run_scheduler():
    """
    Polls the database for Reminders that are ready to be dispatched 
    and hands them off to the local thread pool.
    """
    print(f"[{datetime.utcnow().isoformat()}] Scheduler started...")
    
    while True:
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            
            # Prioritise by Imminence: Day 2 Direction CR-2026-11
            # Where the limit forces a choice between contacts, prioritize appointments that are happening soonest.
            ready_reminders = db.query(Reminder).join(Appointment).filter(
                Reminder.state.in_(['SCHEDULED', 'SNOOZED', 'FAILED', 'BLOCKED_BY_POLICY']),
                Reminder.next_attempt_at <= now
            ).order_by(Appointment.scheduled_at.asc()).all()

            for reminder in ready_reminders:
                try:
                    # Transition to ELIGIBILITY_CHECK
                    ReminderStateMachine.transition(
                        db=db,
                        reminder=reminder,
                        event=ReminderEvent.SCHEDULED_TIME_REACHED,
                        reason="Scheduler picked up the reminder for processing"
                    )
                    
                    # Dispatch to local worker thread
                    executor.submit(process_reminder, reminder.id)
                    print(f"Enqueued Reminder {reminder.id} for processing")
                    
                except Exception as e:
                    print(f"Failed to process Reminder {reminder.id}: {e}")
                    db.rollback()
            
        except Exception as e:
            print(f"Scheduler error: {e}")
            db.rollback()
        finally:
            db.close()
            
        time.sleep(10)  # Poll every 10 seconds

if __name__ == "__main__":
    run_scheduler()
