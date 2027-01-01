# What broke and how I fixed it: sdk-agent-journey-tester

This file records real failures and risks found while building, deploying and hardening this project, and how each one is now guarded. The project was built through outcome-directed agentic engineering: AI agents wrote much of the code, and I set the specs, test harnesses and acceptance gates and verified the results. Evidence for this repo is thin. Entries are design guards backed by tests.

Entries marked **Guarded against** describe a failure mode the code and tests are built to stop. They are not claims that an incident happened.

## 1. Guarded against: trusting the sandbox's own answer

- **What broke / risk:** A sandbox that returns a cached, truncated or wrong result would still let the journey "pass".
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Checking only that a command ran, not that its output is correct.
- **Fix:** The guest program computes a SHA-256, and the journey recomputes it locally. A mismatch raises `StepFailed`.
- **How we verify it stays fixed:** `tests/test_selftest.py::test_full_journey` runs the whole journey, including the hash check, through the local adapter.
- **Evidence:** `sdk_journey/journey.py`; `sdk_journey/guest_tasks.py`.

## 2. Guarded against: the self-test running commands on your own machine by surprise

- **What broke / risk:** The local self-test adapter executes commands, so running it by mistake would touch the developer's machine.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Self-test modes are easy to trigger unintentionally.
- **Fix:** The local adapter refuses to run without `QA_ALLOW_LOCAL_EXEC=true`, works in temporary directories and never installs packages.
- **How we verify it stays fixed:** `tests/test_selftest.py` sets the opt-in explicitly.
- **Evidence:** `sdk_journey/adapters/local_selftest.py`; README "Safety design".

## Lessons that changed how I build

- **Use an independent oracle.** A test that trusts the system under test is not a test.
- **Make dangerous modes opt-in by name.**
