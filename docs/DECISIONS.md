# DECISIONS

## 1. Shared Contact Points
- **Observed behavior**: Multiple residents can share the same mobile phone number or email address (e.g. families).
- **Decision**: Deduplicate within a given time window (e.g. 1 hour). A single combined message will be dispatched. However, a separate contact attempt will be recorded for *each* targeted resident.
- **Reason**: We want to avoid spamming the family phone with multiple distinct messages in a row. However, CR-2026-11 rule 2.3 states "a message directed at one resident counts against that resident only." To respect this, we must decrement the contact capacity for each resident.
- **Tradeoff**: Increased complexity in the provider dispatch layer to combine templates, versus regulatory compliance and reduced spam.

## 2. Landline SMS
- **Observed behavior**: `channels.py` simulates SMS to landlines by rejecting them, but occasionally marking them as "accepted_by_carrier" and dropped.
- **Decision**: Pre-emptively detect landline numbers (e.g., `555-2xx`) in the Policy Engine. Deny SMS dispatch completely before reaching the provider.
- **Reason**: A falsely "delivered" SMS to a landline wastes a contact attempt under the 2-in-7 days limit.
- **Tradeoff**: We must maintain a mapping of landline prefixes or patterns.

## 3. Rolling 7-day Limit Enforcement
- **Observed behavior**: Contact limits apply retroactively and concurrently.
- **Decision**: Enforce strictly via real-time database query (e.g., `SELECT COUNT(*) FROM contact_attempts WHERE resident_id = ? AND requested_at >= NOW() - INTERVAL '7 days'`) within an atomic transaction.
- **Reason**: Avoids race conditions if multiple reminders trigger simultaneously. Caching counters is too risky.
- **Tradeoff**: Slight performance penalty per dispatch.

## 4. Failed Contacts Counting
- **Observed behavior**: A failed contact attempt still counts as one of the allowed 2 contacts in 7 days.
- **Decision**: Log the `contact_attempt` *before* the provider adapter is invoked, ensuring it is counted even if the provider crashes or fails.

## 5. Prioritization Rule
- **Observed behavior**: If the contact limit is hit, some appointments will be blocked.
- **Decision**: We prioritize by Appointment Date (closest first).
- **Reason**: A neutral, defensible metric avoiding protected characteristics as mandated by the regulator.

## 6. Language Fallback
- **Observed behavior**: Some users have languages like `vi`, `so`, etc. Templates may not exist.
- **Decision**: Fallback to English (`en`) but log `fallback_used = true` in the `contact_decision` record.
- **Reason**: Reaching the person in English is better than silence, but we must track the fallback rate.
