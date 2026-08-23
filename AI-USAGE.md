# AI Usage Statement

In accordance with the Brite Spark 2026 rules, this document declares the extent to which Artificial Intelligence (AI) was used during the development of this submission.

## Areas of AI Usage:
1. **Architecture & Strategy:** AI was used to help brainstorm and structure the central policy engine, identifying that opt-outs and quiet hours must be strictly enforced at a single chokepoint rather than at the call sites.
2. **Adapter Implementations:** AI assisted in drafting the integration logic for the external telecom providers (e.g., generating the Twilio and SendGrid SDK integration code within `ChannelAdapter`).
3. **Documentation:** AI was used to draft formatting and structural points in the `README.md` and `DECISIONS.md` files based on the implemented logic.

## Areas where AI was NOT heavily relied upon:
- The core business logic concerning deduplication, the 7-day rolling limits (Surprise Challenge), and the strict fallback loop logic. These were explicitly designed and implemented manually to adhere to the strict edge cases of the provided contact list.
