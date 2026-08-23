import os
from datetime import datetime
from dotenv import load_dotenv

import requests
from requests.auth import HTTPBasicAuth
from core.vault import VaultService
from twilio.rest import Client

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

class ChannelAdapter:
    """
    Adapter layer to interface with the actual messaging providers (Twilio, SendGrid).
    Acts as a Masked Proxy: it accepts tokens, detokenizes them to get real PII,
    and dispatches to the external telecom without exposing the real PII to the core system's logs.
    """
    
    @staticmethod
    def send(channel: str, contact_token: str, body: str, attempt_num: int = 1) -> dict:
        # Detokenize the token to get the real phone/email for the telecom provider
        real_contact = VaultService.detokenize(contact_token)

        try:
            # Dispatch to the external telecom provider using the REAL contact info
            if channel == 'sms':
                if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
                    return {'status': 'failed', 'detail': 'twilio_credentials_missing'}
                
                client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
                message = client.messages.create(
                    body=body,
                    from_=TWILIO_PHONE_NUMBER,
                    to=real_contact
                )
                return {'status': 'delivered', 'detail': f'twilio_sid_{message.sid}'}
                
            elif channel == 'voice':
                if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
                    return {'status': 'failed', 'detail': 'twilio_credentials_missing'}
                
                client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
                call = client.calls.create(
                    twiml=f'<Response><Say>{body}</Say></Response>',
                    to=real_contact,
                    from_=TWILIO_PHONE_NUMBER
                )
                return {'status': 'delivered', 'detail': f'twilio_call_sid_{call.sid}'}
                
            elif channel == 'email':
                if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN]):
                    return {'status': 'failed', 'detail': 'twilio_credentials_missing'}

                url = "https://comms.twilio.com/v1/Emails"
                auth = HTTPBasicAuth(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
                headers = {"Content-Type": "application/json"}
                data = {
                    "from": {
                        "address": f"{TWILIO_ACCOUNT_SID}@twilio.email",
                        "name": "Calder County Reminders"
                    },
                    "to": [{"address": real_contact}],
                    "content": {
                        "subject": "Appointment Reminder",
                        "html": f"<p>{body}</p>"
                    }
                }
                
                response = requests.post(url, auth=auth, headers=headers, json=data)
                if response.status_code in (200, 201, 202):
                    return {'status': 'delivered', 'detail': 'twilio_email_success'}
                else:
                    return {'status': 'failed', 'detail': f'twilio_email_error_{response.status_code}'}
            else:
                return {'status': 'failed', 'detail': f'unsupported_channel_{channel}'}
                
        except Exception as e:
            # Crucial: Any error logging in this proxy layer must use the TOKEN, never the real PII
            print(f"Masked Proxy Error for token {contact_token}: {e}")
            return {'status': 'failed', 'detail': 'proxy_internal_error'}
