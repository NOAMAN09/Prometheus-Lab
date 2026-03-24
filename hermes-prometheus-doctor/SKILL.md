---
name: hermes-prometheus-doctor
description: >-
  Full diagnostic suite for Prometheus Lab. Checks Hermes tools, OpenViking
  server, viking:// path integrity, cron jobs, skill validity, and memory
  health. Use when debugging setup issues or before/after forge runs.
license: MIT
metadata:
  author: neo
  version: "1.0"
  framework: hermes
compatibility: >-
  Requires Hermes Agent runtime and OpenViking CLI (ov) installed.
---

# Hermes Prometheus Doctor

Run a full diagnostic of the Prometheus Lab environment and output a
health report with score (0-100), pass/fail checks, and auto-fix suggestions.

## When to use

- Before running `prometheus-forge` for the first time
- After setup or configuration changes
- When forge iterations fail unexpectedly
- As a periodic health check (can be cron'd)

## How to run

Execute `doctor.py`:

```python
from doctor import run_doctor
report = run_doctor()
```

Or from terminal:

```bash
python doctor.py
```

## Checks performed (8 total)

1. **Hermes tools** — verify `code_execution`, `terminal`, `skill_manage`, `cron`
   are listed and enabled
2. **OpenViking server** — `ov status` returns running; auto-start if down
3. **Viking resources tree** — `viking://resources/` exists and is listable
4. **Viking user tree** — `viking://user/memories/preferences/` accessible
5. **Viking agent tree** — `viking://agent/skills/`, `viking://agent/memories/`,
   `viking://agent/instructions/` all present
6. **Cron jobs** — at least one prometheus-related cron job active
7. **Skills registered** — `prometheus-forge` and `hermes-prometheus-doctor`
   appear in `hermes skills list`
8. **Memory integrity** — `ov find` returns results; evolution log is parseable

## Auto-fix capabilities

- Start OpenViking server if down
- Enable missing Hermes tools
- Create missing viking:// directory stubs
- Register unregistered skills

## Output

Markdown report using [report_template.md](report_template.md)
with pass/fail status indicators and actionable next steps.
Report is saved to `last_report.md` (the template is not overwritten).

## Edge cases

- If Hermes CLI is completely missing, report score 0 with install instructions
- If OpenViking won't start after 2 attempts, skip OV checks and note in report
- Network-dependent checks timeout after 10 seconds
