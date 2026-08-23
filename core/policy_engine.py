from datetime import datetime
from typing import Dict, Any, Tuple
from sqlalchemy.orm import Session
from db.models import Resident, Appointment, ContactPoint, ContactDecision

class PolicyResult:
    def __init__(self, allowed: bool, reason: str = "", metadata: Dict[str, Any] = None):
        self.allowed = allowed
        self.reason = reason
        self.metadata = metadata or {}

class ContactPolicyEngine:
    """
    Centralized Contact Policy Engine.
    No outbound contact may bypass this engine.
    """
    
    POLICY_VERSION = "CR-2026-11-v1"

    @staticmethod
    def evaluate(
        db: Session, 
        resident: Resident, 
        appointment: Appointment, 
        channel: str, 
        contact_point: ContactPoint,
        evaluation_time: datetime = None
    ) -> ContactDecision:
        """
        Evaluate if a contact is allowed based on all active policies.
        Returns a persisted ContactDecision.
        """
        if evaluation_time is None:
            evaluation_time = datetime.utcnow()

        # Execute policies in order of least expensive / most fundamental first.
        checks = [
            ContactPolicyEngine._check_opt_out,
            ContactPolicyEngine._check_quiet_hours,
            ContactPolicyEngine._check_contact_point_health,
            ContactPolicyEngine._check_channel_capability,
            ContactPolicyEngine._check_rolling_limit,
            ContactPolicyEngine._check_deduplication
        ]

        allowed = True
        reason = "All checks passed"
        metadata = {}

        for check_func in checks:
            result = check_func(db, resident, appointment, channel, contact_point, evaluation_time)
            metadata.update(result.metadata)
            if not result.allowed:
                allowed = False
                reason = result.reason
                break

        # Persist the decision for auditability
        decision = ContactDecision(
            resident_id=resident.id,
            appointment_id=appointment.id,
            channel=channel,
            allowed=allowed,
            reason=reason,
            policy_version=ContactPolicyEngine.POLICY_VERSION,
            contacts_last_7_days=metadata.get("contacts_last_7_days", 0),
            decision_timestamp=evaluation_time
        )
        
        db.add(decision)
        db.commit()
        db.refresh(decision)
        
        return decision

    @staticmethod
    def _check_opt_out(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        # Check if the specific channel has an opt-out flag on the resident.
        # Uses getattr for future-proofing (e.g. if 'push_optout' is added later).
        optout_attr = f"{channel}_optout"
        is_opted_out = getattr(resident, optout_attr, False)
        
        if is_opted_out:
            return PolicyResult(
                allowed=False, 
                reason=f"Resident has explicitly opted out of the '{channel}' channel."
            )
            
        return PolicyResult(allowed=True)

    @staticmethod
    def _check_quiet_hours(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        import zoneinfo

        # Convert UTC evaluation time to the resident's local time
        try:
            tz = zoneinfo.ZoneInfo(resident.timezone or 'UTC')
        except Exception:
            tz = zoneinfo.ZoneInfo('UTC')

        if dt.tzinfo is None:
            # Assume UTC if naive
            dt = dt.replace(tzinfo=zoneinfo.ZoneInfo('UTC'))

        local_time = dt.astimezone(tz)
        current_hour = local_time.hour

        # Quiet hours: 22:00 to 07:00 (i.e. >= 22 or < 7)
        if current_hour >= 22 or current_hour < 7:
            # Calculate next eligible at (07:00 of the current or next day in local time)
            if current_hour >= 22:
                next_day = local_time.date() + datetime.timedelta(days=1)
                next_eligible_local = datetime.datetime.combine(next_day, datetime.time(7, 0), tzinfo=tz)
            else:
                next_eligible_local = datetime.datetime.combine(local_time.date(), datetime.time(7, 0), tzinfo=tz)

            # Convert back to UTC for standard storage/processing
            next_eligible_utc = next_eligible_local.astimezone(zoneinfo.ZoneInfo('UTC'))

            return PolicyResult(
                allowed=False, 
                reason=f"Quiet hours in effect. Resident local time is {local_time.strftime('%H:%M')}.",
                metadata={"next_eligible_at": next_eligible_utc.isoformat()}
            )

        return PolicyResult(allowed=True)

    @staticmethod
    def _check_contact_point_health(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        if cp.status == 'SUSPECTED_STALE':
            return PolicyResult(allowed=False, reason="Contact point is marked as stale")
        return PolicyResult(allowed=True)

    @staticmethod
    def _check_channel_capability(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        from core.contacts import ContactModelService
        
        # We can dynamically infer capabilities to protect against dirty data imports
        # or rely on the DB fields if they were set properly during ingestion.
        # We will dynamically infer here to be strictly safe.
        capabilities = ContactModelService.infer_capabilities(cp.type, cp.value)
        
        capability_flag = f"can_{channel}"
        if not capabilities.get(capability_flag, False):
            return PolicyResult(
                allowed=False, 
                reason=f"Contact point '{cp.value}' (type: {cp.type}) lacks structural capability to receive '{channel}'."
            )
            
        return PolicyResult(allowed=True)

    @staticmethod
    def _check_rolling_limit(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        from datetime import timedelta
        from sqlalchemy import select
        from db.models import ContactAttempt

        # Query all attempts in the last 7 days
        seven_days_ago = dt - timedelta(days=7)
        
        # We need the count, but we also need the exact timestamps to determine next_eligible_at if blocked
        stmt = (
            select(ContactAttempt.requested_at)
            .where(ContactAttempt.resident_id == resident.id)
            .where(ContactAttempt.requested_at > seven_days_ago)
            .order_by(ContactAttempt.requested_at.asc())
        )
        
        recent_attempts = db.execute(stmt).scalars().all()
        count = len(recent_attempts)
        
        metadata = {"contacts_last_7_days": count}
        
        if count >= 2:
            # The resident has already had 2 or more contacts in the 7-day window.
            # Next eligible contact is 7 days after the oldest of the recent contacts that contribute to the limit.
            # Since we only allow 2, they will drop below 2 when the oldest of the current window expires.
            oldest_in_window = recent_attempts[0]
            next_eligible_at = oldest_in_window + timedelta(days=7)
            
            return PolicyResult(
                allowed=False, 
                reason="Resident has reached the maximum limit of 2 contacts in the rolling 7-day period.", 
                metadata={"contacts_last_7_days": count, "next_eligible_at": next_eligible_at.isoformat()}
            )
            
        return PolicyResult(allowed=True, metadata=metadata)

    @staticmethod
    def _check_deduplication(db: Session, resident: Resident, appointment: Appointment, channel: str, cp: ContactPoint, dt: datetime) -> PolicyResult:
        from datetime import timedelta
        from sqlalchemy import select
        from db.models import ContactAttempt

        # Deduplication Rule: 
        # Prevent sending the exact same message to the exact same contact point 
        # for the exact same appointment within a cool-down window (e.g., 24 hours).
        # This protects against duplicate worker executions, retry storms, or shared 
        # contact points triggering multiple identical reminders.
        
        cooldown_period = dt - timedelta(hours=24)

        stmt = select(ContactAttempt.id).where(
            ContactAttempt.appointment_id == appointment.id,
            ContactAttempt.contact_point_value == cp.value,
            ContactAttempt.channel == channel,
            ContactAttempt.requested_at >= cooldown_period
        ).limit(1)
        
        existing_attempt = db.execute(stmt).scalar_one_or_none()

        if existing_attempt:
            return PolicyResult(
                allowed=False, 
                reason="Deduplication: An identical reminder was already dispatched to this contact point within the last 24 hours."
            )

        return PolicyResult(allowed=True)
