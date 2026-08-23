from datetime import datetime, timedelta
from typing import List, Optional
from db.models import ContactPoint

class ContactModelService:
    """
    Domain logic for Contact Points.
    Handles capability resolution and staleness detection.
    """

    STALE_THRESHOLD_FAILURES = 3

    @staticmethod
    def is_landline_pattern(number: str) -> bool:
        """
        Numbers in the 555-2xx block are landlines.
        The mock carrier knows this. We must know this to prevent 
        false positives (e.g. carrier accepts SMS but drops it).
        """
        if not number:
            return False
        try:
            # Assuming format like XXX-XXX-XXXX
            parts = number.split('-')
            if len(parts) >= 2:
                prefix = int(parts[1])
                return 200 <= prefix <= 249
        except Exception:
            pass
        return False

    @staticmethod
    def infer_capabilities(contact_type: str, value: str) -> dict:
        """
        Determine what a contact point is structurally capable of receiving.
        """
        capabilities = {
            'can_sms': False,
            'can_voice': False,
            'can_email': False,
            'can_push': False,
            'can_whatsapp': False
        }

        if contact_type == 'email':
            capabilities['can_email'] = True
        elif contact_type == 'mobile':
            # Even if labeled mobile, verify it's not a known landline range
            if ContactModelService.is_landline_pattern(value):
                capabilities['can_voice'] = True
            else:
                capabilities['can_voice'] = True
                capabilities['can_sms'] = True
                capabilities['can_whatsapp'] = True  # Assuming mobile implies WA capability for our rules
        elif contact_type == 'landline':
            capabilities['can_voice'] = True

        return capabilities

    @staticmethod
    def evaluate_staleness(contact: ContactPoint) -> bool:
        """
        Determine if the contact point should be marked as STALE
        based on delivery history.
        """
        if contact.consecutive_failures >= ContactModelService.STALE_THRESHOLD_FAILURES:
            return True
        return False

    @staticmethod
    def record_delivery_outcome(contact: ContactPoint, status: str, detail: str) -> None:
        """
        Update the health/staleness of the contact point based on provider callback.
        """
        hard_failures = ['unknown_subscriber', 'hard_bounce', 'unroutable_landline', 'number_unobtainable']
        
        if status == 'delivered' or status == 'answered':
            contact.consecutive_failures = 0
            contact.status = 'ACTIVE'
        elif status == 'failed':
            if detail in hard_failures:
                # Immediate stale for known hard bounces
                contact.consecutive_failures += ContactModelService.STALE_THRESHOLD_FAILURES
            else:
                contact.consecutive_failures += 1

        if ContactModelService.evaluate_staleness(contact):
            contact.status = 'SUSPECTED_STALE'
