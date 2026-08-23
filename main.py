import threading
import uvicorn
from fastapi import FastAPI

# Import routers
from api.webhooks import router as webhooks_router
from api.appointments import router as appointments_router
from api.audit import router as audit_router
from api.metrics import router as metrics_router

# Import scheduler
from workers.scheduler import run_scheduler
from db.models import Base
from sqlalchemy import create_engine

app = FastAPI(title="Calder County Reminder System")

app.include_router(webhooks_router)
app.include_router(appointments_router)
app.include_router(audit_router)
app.include_router(metrics_router)

def start_api():
    uvicorn.run(app, host="127.0.0.1", port=8000)

def main():
    print("Initializing Database...")
    engine = create_engine("sqlite:///reminder_system.db")
    Base.metadata.create_all(engine)
    print("Database ready.")
    
    # Start scheduler daemon thread
    print("Starting Background Scheduler...")
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    # Start API server in main thread
    print("Starting API Server on http://127.0.0.1:8000 ...")
    start_api()

if __name__ == "__main__":
    main()
