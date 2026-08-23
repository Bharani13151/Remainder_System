# Architectural Decisions: Problem 7 (The Reminder That Reaches)

This document details the critical edge cases discovered in the provided contact list and how the system architecture gracefully handles them to meet the strict "floor" requirements of the Brite Spark 2026 challenge.

## 1. Definition of Success
**Observation:** "Messages sent is not a measure of anything."
**Decision:** Success is explicitly defined as **Resident Acknowledgement**. A reminder is only considered successful when a resident replies (e.g., via SMS or Email) with an affirmative confirmation (like "CONFIRM"), which triggers a webhook. The webhook transitions the reminder state to `ACKNOWLEDGED`. The `/metrics` endpoint dynamically queries the database to report the System Success Rate (Acknowledged Appointments / Total Appointments).

## 2. Shared Contact Points (Two people, one phone, two appointments)
**Observation:** Some contact points in the list serve more than one resident. A naive system would either spam the phone repeatedly or incorrectly deduplicate the second person's reminder.
**Decision:** 
* **Deduplication (`core.policy_engine._check_deduplication`)**: Checks if a reminder was already sent to the exact same contact point *for the exact same appointment*. Since two residents have two different `appointment_id`s, they will both correctly receive their reminders.
* **Rolling Limits (`core.policy_engine._check_rolling_limit`)**: The Surprise Challenge limits contacts to 2 per 7 days. This limit is explicitly queried by `resident_id`, not by `contact_point_value`. Therefore, a shared phone will not artificially max out a resident's quota just because their partner received a message.

## 3. Strict Opt-Outs & Future-Proofing
**Observation:** An opt-out that a new feature can accidentally ignore was never an opt-out.
**Decision:** Opt-outs are not checked politely at the call site (e.g., inside the webhook or the dispatch worker). Instead, `ContactPolicyEngine.evaluate()` acts as an unavoidable central chokepoint. Every single outbound dispatch must pass through this engine. It uses `getattr(resident, f"{channel}_optout")` to dynamically block channels, ensuring no future code path can route around the restriction.

## 4. Quiet Hours Calculation
**Observation:** Sending a message at an hour that is not the middle of the night.
**Decision:** The system strictly calculates Quiet Hours (22:00 to 07:00) using the **resident's local timezone**, not the server's UTC time. If a resident is in quiet hours, the policy engine rejects the contact and returns a `next_eligible_at` timestamp (07:00 local time) so the scheduler knows precisely when to safely resume.

## 5. Channel Fallback & Stopping Rule
**Observation:** A fallback loop without a stopping rule is harassment with retry logic.
**Decision:** The `EscalationEngine` strictly enforces a sequence (`sms` -> `voice` -> `email`) and a `MAX_ESCALATION_DEPTH` of 3. If a reminder hits this depth without success, it explicitly transitions to the `ESCALATION_EXHAUSTED` state and is purged from the active retry queue.

## 6. Language Fallback & Stale Contact Points
**Observation:** The contact list contains varying language preferences and stale records.
**Decision:** 
* **Language**: The `TemplateService` honors the resident's specific language preference. If the exact translation template is missing from the database, it safely falls back to English (`en`) rather than failing silently, ensuring critical appointment info is still dispatched.
* **Stale Records**: The system supports a `SUSPECTED_STALE` flag on contact points. The central policy engine immediately blocks dispatches to these endpoints (`_check_contact_point_health`), preventing the system from wasting escalation attempts on dead lines.

---

## 7. Day 2 Update: Direction CR-2026-11 (Rolling Contact Limits)
**Observation:** The regulator issued a new direction limiting contacts to 2 per rolling 7 days per resident across all channels, applying retroactively. It also required a stated and defensible prioritization strategy when limits force choices between contacts.
**Decision:**
* **Retrospective Application & Counting:** No changes were actually needed to the `ContactPolicyEngine._check_rolling_limit` logic! Because the existing engine queries the `ContactAttempt` table (which serves as an immutable, centralized audit log of all historical attempts, failed or delivered) and evaluates the count using `dt - timedelta(days=7)`, it *already* applied the rule retrospectively to exact seconds, across all channels, per resident.
* **Prioritisation (The Modification):** The only missing requirement was prioritization (Rule 4.2). The scheduler originally fetched reminders implicitly in database insertion order. This was indefensible. I modified `workers/scheduler.py` to explicitly `JOIN` with the `Appointment` table and `ORDER BY Appointment.scheduled_at ASC`. 
  * *Defense:* If a resident's quota forces a choice between reminders, the most imminent appointments receive priority. This maximizes immediate attendance impact while respecting the limit constraint.
