# Prometheus Lab

A small toolkit for [Hermes](https://github.com/NousResearch) that tries to **improve agent skills automatically**: propose a skill, run a fixed benchmark suite, score the run, keep what gets better, and optionally log everything into [OpenViking](https://github.com/volcengine/OpenViking) so you have a paper trail in `viking://`.

The idea is borrowed from [Karpathy’s AutoResearch](https://github.com/karpathy/autoresearch)—tight loop, cheap feedback, stop when you’re not gaining anything.

---

## What you actually get

Two Hermes skills plus a bit of glue:

- **`prometheus-forge`** — the iteration loop (`forge_loop.py`): draft skill text → benchmarks → metrics → persist best attempt → register a bundle under `~/.hermes/skills/` and (if Hermes supports it) schedule a nightly cron.
- **`hermes-prometheus-doctor`** — sanity checks (Hermes tools, OpenViking, paths, skills registered, etc.) and a markdown report you can read or drop in CI later.

Neither replaces your judgment; they automate the boring part of “try another wording and see if the numbers move.”

---

## How the forge loop works

You give a **goal** (e.g. `tweet-writer`). Each iteration:

1. Proposes or revises skill instructions (today that goes through Hermes `code_execution`, with a simple fallback if that isn’t available).
2. Writes a temporary `SKILL.md` under `prometheus-forge/.forge-temp/`.
3. Runs **five** benchmark tasks (`tests/benchmark_tasks.py`)—again via Hermes `code_execution`.
4. Scores **four** metrics and an overall composite (`scripts/metrics_evaluator.py`).
5. **Keeps** the iteration only if the overall score **beats** the previous best; otherwise it **stops** (no endless churn on regressions).
6. If OpenViking is up, logs evolution and skill snapshots under `viking://agent/...`.

Rough picture:

```
Goal: "tweet-writer"
  iter 1 → benchmark → score → keep [+]
  iter 2 → benchmark → score → keep [+]
  iter 3 → benchmark → score → worse [x] → stop, ship best
  → register best bundle → optional cron for another pass at 04:00
```

### Metrics (every iteration)

| Metric | Range | Meaning |
|--------|--------|--------|
| `success_rate` | 0.0–1.0 | Share of benchmarks that passed their checks |
| `avg_tokens` | int | Rough token proxy (word-count style), averaged across tasks |
| `latency_seconds` | float | Mean wall time per benchmark |
| `quality_score` | 1–10 | LLM judge when available; heuristic otherwise |

Iteration summaries also land in `prometheus-forge/results.tsv` when a run improves.

---

## Repo layout

```
prometheus-lab/
├── prometheus-forge/
│   ├── SKILL.md                 # Skill spec for Hermes
│   ├── forge_loop.py            # Entry point for the loop
│   ├── scripts/
│   │   ├── metrics_evaluator.py
│   │   └── ov_helpers.py      # Thin wrappers around `ov` CLI
│   └── tests/
│       └── benchmark_tasks.py
├── hermes-prometheus-doctor/
│   ├── SKILL.md
│   ├── doctor.py
│   └── report_template.md
├── setup.sh
└── README.md
```

### Where OpenViking puts things

If the server is running and `ov` is configured, the lab expects paths like:

```
viking://
├── resources/
├── user/memories/preferences/   # User-facing prefs (forge reads a slice of this)
└── agent/
    ├── skills/                    # Snapshots of forged skill content
    ├── memories/                  # Evolution / metrics history
    └── instructions/
```

If OpenViking isn’t there, the helpers fall back to a local JSON cache under `~/.hermes/skills/prometheus-lab/.cache/` so you’re not dead in the water.

---

## Quick start

From the directory where you cloned this repo:

```bash
chmod +x setup.sh && ./setup.sh
```

That script tries to: install or locate OpenViking, start `openviking-server` if needed, enable the Hermes tools this lab expects, register both skills, seed basic `viking://` entries, and run the doctor once.

If you prefer to register skills yourself inside the Hermes TUI:

```
register skill prometheus-forge
register skill hermes-prometheus-doctor
```

Run a forge pass manually:

```bash
python3 prometheus-forge/forge_loop.py "your-goal-here"
# optional: --max-iters 5
```

Health check only:

```bash
python3 hermes-prometheus-doctor/doctor.py
```

Report is written next to the doctor as `last_report.md`.

---

## Requirements

- Python **3.10+**
- **Hermes** agent runtime with tools this repo calls (`code_execution`, `terminal`, `skill_manage`, `cron`—see each skill’s `SKILL.md` for the exact list)
- **OpenViking** CLI and server when you want `viking://` persistence (`pip install openviking` or the upstream install paths—see [their README](https://github.com/volcengine/OpenViking))

---

## Roadmap (honest backlog)

- Harden `setup.sh`: idempotent runs, clearer failures, platform notes, pinned or checked dependency versions.
- Richer orchestration: sub-agents, parallel evolution tracks, rollback story if a “better” iteration is actually worse in production.

---

## License

MIT
