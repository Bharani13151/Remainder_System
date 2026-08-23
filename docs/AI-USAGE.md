# AI Usage

**What AI was used for:**
- Analyzing the dataset and identifying edge cases.
- Proposing the initial architecture, including the Contact Policy Engine.
- Generating the initial drafts of DECISIONS.md, DATA_PROFILE.md, and AI-USAGE.md.

**What prompts were used:**
- Analyzed the CR-2026-11 direction and original problem requirements as supplied by the user prompt.

**What code was AI-assisted:**
- Data profiling script for parsing the CSV files.
- DOCX text extraction script.
- Repository structure initialization.

**What was manually reviewed:**
- Edge case resolution strategies, notably the shared contact point deduplication.
- The CR-2026-11 rule interpretation.

**What was tested:**
- Ran the data profiling python script on the provided `appointments.csv` and `contacts.csv` datasets.

**What assumptions were rejected:**
- Rejected the assumption that "delivered" status from the mock channels means the user was reached.
- Rejected the assumption that we should retry failed contacts endlessly (they consume the regulatory limit).
