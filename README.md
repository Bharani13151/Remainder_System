# Calder County Reminder System

The Calder County Reminder System is a robust application built with FastAPI designed to manage appointments, handle webhooks, and track system metrics and audit logs. It features a REST API and a background scheduler for automated tasks.

## Features
- **Intelligent Policy Engine**: Enforces quiet hours (by local timezone), opt-outs, deduplication, and regulatory limits (max 2 contacts per rolling 7 days).
- **Multi-Channel Fallback**: Escalates automatically from SMS -> Voice -> Email using Twilio.
- **Smart Prioritisation**: Automatically prioritizes imminent appointments when a resident nears their contact limit quota.
- **True Success Metrics**: Measures business success (Resident Acknowledgements via webhooks) rather than just "messages sent."
- **Appointments Management**: API endpoints to manage scheduling and reminders.
- **Background Scheduler**: A daemon thread running alongside the server to execute scheduled background tasks.

## Requirements
To run this project, you need the following installed on your system:
- Python 3.8 or higher
- A virtual environment (recommended)

The main Python dependencies include:
- `fastapi` and `uvicorn` (Web Framework & Server)
- `SQLAlchemy` (Database ORM)
- `rq` and `redis` (Task Queues)
- `twilio` and `requests` (Messaging APIs - SMS, Voice, and Email)
- `pytest` (Testing)

You can find the full list of requirements in the `requirements.txt` file.

## Setup and Installation

1. **Navigate to the project directory:**
   ```bash
   cd "d:/Project/Alter system/reminder_system"
   ```

2. **Activate the virtual environment:**
   The project already has a virtual environment (`venv`) set up. Activate it using:
   
   - **On Windows:**
     ```powershell
     .\venv\Scripts\activate
     ```
   - **On macOS/Linux:**
     ```bash
     source venv/bin/activate
     ```
   
   *(If for any reason you need to recreate it, run `python -m venv venv` followed by `pip install -r requirements.txt`)*

3. **Configure Environment Variables (Messaging APIs):**
   To send actual SMS, Voice, and Email reminders, the system requires Twilio API credentials.
   - Copy the provided template: `cp .env.example .env`
   - Open `.env` and fill in your Twilio (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`).
   - *Note: SendGrid is no longer required as emails are natively handled via the Twilio Communications API.*

## Architecture & Decisions
For a deep dive into how edge cases (shared phones, quiet hours, language fallbacks) and regulatory rules were handled, please see [DECISIONS.md](DECISIONS.md).

For the AI declaration regarding the challenge, see [AI-USAGE.md](AI-USAGE.md).

## How to Run

1. **Start the Application:**
   With the virtual environment active, execute the main script:
   ```bash
   python main.py
   ```
   *Note: This will automatically initialize the SQLite database, start the background scheduler, and launch the API server on port 8000.*

2. **Access the API:**
   Once the server starts, you can interact with it via your browser:
   - **Base URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
   - **Interactive API Documentation (Swagger UI):** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
   - **Alternative API Docs (ReDoc):** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

## Testing
To run the automated test suite, ensure your virtual environment is active and run:
```bash
pytest
```
