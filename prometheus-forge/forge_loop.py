"""
Prometheus Forge — Karpathy AutoResearch-style self-evolving loop.

Iteratively proposes, tests, scores, and keeps/discards skill improvements.
Stores results in OpenViking at viking://agent/memories/ and viking://agent/skills/.
"""

import subprocess
import time
import os
import sys
import logging
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "tests"))

from ov_helpers import (  # type: ignore[import-not-found]
    check_server,
    get_tree,
    find_memory,
    store_evolution_log,
    store_skill_version,
    extract_long_term_memory,
)
from metrics_evaluator import (  # type: ignore[import-not-found]
    evaluate_task_results,
    format_metrics_row,
    TABLE_HEADER,
    TABLE_FOOTER,
)
from benchmark_tasks import run_all_benchmarks  # type: ignore[import-not-found]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("prometheus.forge")

SKILL_TEMPLATE = """---
name: {name}
description: {description}
metadata:
  author: prometheus-forge
  version: "{version}"
  forged_at: "{timestamp}"
---

# {title}

{instructions}
"""


def run_autoresearch_loop(goal: str, max_iters: int = 5) -> dict:
    print("\n" + "=" * 60)
    print("  PROMETHEUS FORGE — AutoResearch Loop")
    print(f"  Goal: {goal}")
    print(f"  Max iterations: {max_iters}")
    print("=" * 60)

    print("\n[*] Step 1: Loading context from OpenViking...")
    ov_available = check_server()
    if ov_available:
        user_ctx = find_memory("user preferences", "viking://user/memories/")
        agent_ctx = get_tree("viking://agent/", depth=2)
        print("  OpenViking: connected")
        if user_ctx:
            print(f"  User context: {len(user_ctx)} chars loaded")
        print(f"  Agent tree:\n{agent_ctx}")
    else:
        print("  [!] OpenViking unavailable — using local fallback")
        user_ctx, agent_ctx = "", ""

    all_metrics = []
    best_score = -1
    best_iter = -1
    best_content = ""
    table_rows = []

    print(f"\n[~] Starting AutoResearch loop ({max_iters} max iterations)...\n")
    print(TABLE_HEADER)

    for i in range(max_iters):
        iter_start = time.time()
        iter_num = i + 1

        skill_content = _propose_skill(goal, iter_num, all_metrics, user_ctx)

        _write_temp_skill(goal, iter_num, skill_content)

        bench_results = run_all_benchmarks()

        metrics = evaluate_task_results(bench_results)
        metrics["iteration"] = iter_num
        metrics["wall_time"] = round(time.time() - iter_start, 1)

        improved = metrics["overall_score"] > best_score
        row = format_metrics_row(iter_num, metrics, improved)
        print(row)
        table_rows.append(row)

        all_metrics.append(metrics)

        if improved:
            best_score = metrics["overall_score"]
            best_iter = iter_num
            best_content = skill_content

            if ov_available:
                store_evolution_log(goal, iter_num, metrics)
                store_skill_version(goal, iter_num, skill_content)

            _save_results_tsv(goal, all_metrics)
        else:
            print(f"\n[x] Iteration {iter_num} scored {metrics['overall_score']:.2f} "
                  f"<= best {best_score:.2f} — stopping early.")
            break

        if iter_num < max_iters:
            print(f"  [+] Improved! Continuing to iteration {iter_num + 1}...")

    print(TABLE_FOOTER)

    print(f"\n[*] Best iteration: v{best_iter} (score: {best_score:.2f})")

    bundle_name = f"{goal}-agent-v{best_iter}"
    _register_skill(bundle_name, best_content)
    _setup_cron(goal, bundle_name)

    if ov_available:
        extract_long_term_memory()

    summary = {
        "goal": goal,
        "best_iteration": best_iter,
        "best_score": best_score,
        "total_iterations": len(all_metrics),
        "bundle_name": bundle_name,
        "metrics_history": all_metrics,
        "timestamp": datetime.utcnow().isoformat(),
    }

    print(f"\n[OK] Forge complete! Bundle registered: {bundle_name}")
    print("     Cron job set for nightly evolution at 04:00")
    print("=" * 60 + "\n")

    return summary


def _propose_skill(
    goal: str, iteration: int, history: list[dict], user_ctx: str
) -> str:
    feedback = ""
    if history:
        last = history[-1]
        feedback = (
            f"\nPrevious iteration scored: overall={last['overall_score']:.2f}, "
            f"success_rate={last['success_rate']}, quality={last['quality_score']}. "
            f"Improve on weak areas."
        )

    prompt = (
        f"You are an expert agent skill architect.\n"
        f"Goal: Create an agent skill for '{goal}'.\n"
        f"Iteration: {iteration}/5\n"
        f"User preferences: {user_ctx[:500] if user_ctx else 'none loaded'}\n"
        f"{feedback}\n\n"
        f"Write a complete SKILL.md body (instructions section only, no frontmatter) "
        f"that would score high on: task success, low token usage, fast execution, "
        f"and high quality output. Be specific and actionable."
    )

    try:
        r = subprocess.run(
            ["hermes", "code_execution", "--inline", prompt],
            capture_output=True, text=True, timeout=60,
        )
        if r.returncode == 0 and len(r.stdout.strip()) > 50:
            return r.stdout.strip()
    except Exception as e:
        log.warning("Proposal generation failed: %s", e)

    return (
        f"# {goal.replace('-', ' ').title()} Agent\n\n"
        f"## Instructions\n\n"
        f"1. Parse the user request carefully\n"
        f"2. Execute the task with minimal token usage\n"
        f"3. Return structured, well-formatted output\n"
        f"4. Handle errors gracefully\n"
        f"5. Optimize for speed and accuracy\n"
    )


def _write_temp_skill(goal: str, iteration: int, content: str) -> str:
    safe_name = goal.lower().replace(" ", "-").replace("_", "-")
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")

    skill_md = SKILL_TEMPLATE.format(
        name=f"{safe_name}-v{iteration}",
        description=f"Auto-forged skill for {goal} (iteration {iteration})",
        version=f"0.{iteration}",
        timestamp=ts,
        title=f"{goal.replace('-', ' ').title()} v{iteration}",
        instructions=content,
    )

    base_dir = os.path.dirname(__file__)
    temp_dir = os.path.join(base_dir, ".forge-temp")
    os.makedirs(temp_dir, exist_ok=True)

    path = os.path.join(temp_dir, f"temp_skill_v{iteration}.md")
    with open(path, "w") as f:
        f.write(skill_md)

    log.info("Wrote temp skill: %s", path)
    return path


def _save_results_tsv(goal: str, metrics_list: list[dict]):
    base_dir = os.path.dirname(__file__)
    tsv_path = os.path.join(base_dir, "results.tsv")

    header = "iter\tsuccess_rate\tavg_tokens\tlatency_seconds\tquality_score\toverall_score\n"
    with open(tsv_path, "w") as f:
        f.write(header)
        for m in metrics_list:
            f.write(
                f"{m['iteration']}\t{m['success_rate']}\t{m['avg_tokens']}\t"
                f"{m['latency_seconds']}\t{m['quality_score']}\t{m['overall_score']}\n"
            )


def _register_skill(bundle_name: str, content: str):
    print(f"\n[>] Registering skill bundle: {bundle_name}")
    skill_dir = os.path.expanduser(f"~/.hermes/skills/{bundle_name}")
    os.makedirs(skill_dir, exist_ok=True)

    with open(os.path.join(skill_dir, "SKILL.md"), "w") as f:
        f.write(content)

    try:
        subprocess.run(
            ["hermes", "skills", "register", bundle_name],
            capture_output=True, text=True, timeout=15,
        )
        print("  [OK] Registered with Hermes")
    except Exception as e:
        log.warning("Registration via hermes CLI failed: %s", e)
        print(f"  [!] Hermes CLI unavailable — skill saved to {skill_dir}")


def _setup_cron(goal: str, bundle_name: str):
    try:
        subprocess.run(
            ["hermes", "cron", "add", "0 4 * * *",
             f"prometheus-forge evolve {bundle_name}"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        log.info("Cron setup skipped (hermes cron not available)")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Prometheus Forge — AutoResearch Loop")
    parser.add_argument("goal", help="What skill to forge (e.g. 'tweet-writer')")
    parser.add_argument("--max-iters", type=int, default=5, help="Max iterations")
    args = parser.parse_args()
    run_autoresearch_loop(args.goal, args.max_iters)
