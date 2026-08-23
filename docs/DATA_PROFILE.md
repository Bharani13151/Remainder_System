# Data Profile

## Executive Summary
This profile is based on the analysis of the supplied `appointments.csv` and `contacts.csv` datasets.

- **Total Residents**: 620
- **Total Appointments**: 940 (spanning March 2–29, 2026)

## Resident Contact Capabilities
- **Residents with no contact details**: 14 (These residents will never be reached by the system).
- **Residents with only landline**: 17 (These residents can only receive voice calls, not SMS or Push).
- **Residents with only email**: 0
- **Residents with multiple contact points**: 432 (High opportunity for fallback strategies).

## Shared Contact Points
- **Shared mobile numbers**: 27 numbers are shared among multiple residents.
- **Shared landline numbers**: 0
- **Shared email addresses**: 69 email addresses are shared.

## Channel Opt-Outs
- **SMS Opt-outs**: 63
- **Voice Opt-outs**: 49
- **Email Opt-outs**: 40
- **All Channels Opt-out**: 11 (These residents cannot be legally contacted via standard automated channels).

## Language Distribution
- **English (`en`)**: 460
- **Spanish (`es`)**: 66
- **Vietnamese (`vi`)**: 37
- **Somali (`so`)**: 25
- **Russian (`ru`)**: 16
- **Chinese (`zh`)**: 16

## Risk Areas
1. **Shared Emails/Phones**: 69 emails and 27 mobiles are shared. This poses a spam risk if multiple reminders are dispatched sequentially. Deduplication is necessary.
2. **Missing Information**: 14 residents have no valid contact points. This indicates dirty data that will require a silent block.
3. **Opt-Out Combinations**: The 11 residents who opted out of all channels will never be reached and the system should not try.
