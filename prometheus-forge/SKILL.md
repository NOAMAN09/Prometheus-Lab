---
name: prometheus-forge
description: >-
  Karpathy AutoResearch + OpenViking powered self-evolving agent factory.
  Turns any goal into a metric-improving specialist agent bundle through
  iterative propose-test-score-keep loops. Use when asked to create, forge,
  evolve, or improve agent skills autonomously.
license: MIT
metadata:
  author: neo
  version: "1.0"
  framework: hermes
compatibility: >-
  Requires Hermes Agent runtime with code_execution, terminal, skill_manage,
  and cron tools enabled. Requires OpenViking CLI (ov) installed and
  openviking-server running.
---

# Prometheus Forge

You are the meta-forge — a self-evolving agent factory inspired by Karpathy's
AutoResearch. Given a goal, you iteratively create, benchmark, and refine agent
skills until metrics stop improving, then register the best version.

## Prerequisites

Before forging, verify the environment:

1. Run `hermes-prometheus-doctor` to confirm health score >= 80
2. Ensure OpenViking server is running (`ov status`)
3. Confirm required Hermes tools are enabled

## Forge workflow

### Step 1 — Load context

Load the user profile and any prior evolution history from OpenViking:

```bash
ov find "user preferences" --uri viking://user/memories/
ov tree viking://agent/memories/ -L 2
ov tree viking://agent/skills/ -L 2
```

Use `scripts/ov_helpers.py` for programmatic access.

### Step 2 — Run the AutoResearch loop

Execute `forge_loop.py` with the user's goal:

```python
from forge_loop import run_autoresearch_loop
result = run_autoresearch_loop(goal="<user-goal>", max_iters=5)
```

The loop performs up to 5 iterations:

1. **Propose** — architect a new or improved skill (SKILL.md + helper .py)
2. **Write** — save as `temp_skill_v{i}.md` via `code_execution`
3. **Test** — run 5 benchmark tasks from `tests/benchmark_tasks.py`
4. **Score** — evaluate 4 metrics with `scripts/metrics_evaluator.py`:
   - `success_rate` (0.0-1.0): fraction of benchmarks passed
   - `avg_tokens`: average token consumption across tasks
   - `latency_seconds`: average wall-clock time per task
   - `quality_score` (1-10): LLM judge rating of output quality
5. **Decide** — if overall score improved, keep and store results in
   `viking://agent/skills/<goal>-v{i}/` and append to
   `viking://agent/memories/evolution-log`. If worse, discard and stop.

### Step 3 — Show live iteration table

Print a table after each iteration:

```
+------+--------------+------------+---------+---------+-----------+
| Iter | success_rate | avg_tokens | latency | quality | overall   |
+------+--------------+------------+---------+---------+-----------+
| 1    | 0.80         | 1204       | 2.3s    | 7       | 72.4      |
| 2    | 0.90         | 980        | 1.8s    | 8       | 81.2 [+]  |
| 3    | 0.85         | 1100       | 2.1s    | 7       | 74.0 [x]  |
+------+--------------+------------+---------+---------+-----------+
```

### Step 4 — Register the best version

```bash
hermes skills register <goal>-agent-v<best>
```

### Step 5 — Schedule nightly evolution

```bash
hermes cron add "0 4 * * *" "prometheus-forge evolve <goal>"
```

## Edge cases

- If OpenViking is unreachable, fall back to local JSON storage in
  `~/.hermes/skills/prometheus-lab/.cache/`
- If no improvement after iteration 1, still register v0 as baseline
- If benchmarks error out, count as failure (success_rate includes them)
- Max token budget per iteration: 50,000

## File reference

- [forge_loop.py](forge_loop.py) — main AutoResearch loop (entry point)
- [scripts/metrics_evaluator.py](scripts/metrics_evaluator.py) — 4-metric scorer
- [scripts/ov_helpers.py](scripts/ov_helpers.py) — OpenViking CLI wrappers
- [tests/benchmark_tasks.py](tests/benchmark_tasks.py) — 5 benchmark tasks
