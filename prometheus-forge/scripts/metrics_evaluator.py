"""
4-metric evaluator for Prometheus Forge iterations.

Metrics:
  - success_rate  (0.0-1.0) : fraction of benchmark tasks that passed
  - avg_tokens    (int)     : average token count across tasks
  - latency_seconds (float) : average wall-clock seconds per task
  - quality_score (1-10)    : LLM judge or deterministic heuristic
"""

import subprocess
import logging

log = logging.getLogger("prometheus.eval")


def evaluate_task_results(results: list[dict]) -> dict:
    if not results:
        return {
            "success_rate": 0.0,
            "avg_tokens": 0,
            "latency_seconds": 0.0,
            "quality_score": 1,
            "overall_score": 0.0,
        }

    successes = sum(1 for r in results if r.get("success"))
    total = len(results)
    success_rate = successes / total

    tokens = [r.get("tokens", 0) for r in results]
    avg_tokens = sum(tokens) // max(len(tokens), 1)

    latencies = [r.get("latency", 0.0) for r in results]
    avg_latency = sum(latencies) / max(len(latencies), 1)

    quality_score = _judge_quality(results)

    overall = _compute_overall(success_rate, avg_tokens, avg_latency, quality_score)

    metrics = {
        "success_rate": round(success_rate, 3),
        "avg_tokens": avg_tokens,
        "latency_seconds": round(avg_latency, 2),
        "quality_score": quality_score,
        "overall_score": round(overall, 2),
    }

    log.info("Metrics: %s", metrics)
    return metrics


def _judge_quality(results: list[dict]) -> int:
    """
    Try LLM judge via Hermes code_execution. Falls back to deterministic
    heuristic based on success rate + output length.
    """
    try:
        outputs = [r.get("output", "") for r in results if r.get("success")]
        if not outputs:
            return 1

        prompt = _build_judge_prompt(outputs)
        r = subprocess.run(
            ["hermes", "code_execution", "--inline", prompt],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            score = _parse_score(r.stdout)
            if 1 <= score <= 10:
                return score
    except Exception as e:
        log.debug("LLM judge unavailable (%s), using heuristic", e)

    return _heuristic_quality(results)


def _build_judge_prompt(outputs: list[str]) -> str:
    samples = "\n---\n".join(o[:500] for o in outputs[:3])
    return (
        "Rate the overall quality of these agent outputs on a scale of 1-10. "
        "Consider completeness, accuracy, formatting, and usefulness. "
        "Reply with ONLY a single integer.\n\n"
        f"Outputs:\n{samples}"
    )


def _parse_score(text: str) -> int:
    for word in text.strip().split():
        word = word.strip(".,;:!?")
        if word.isdigit():
            val = int(word)
            if 1 <= val <= 10:
                return val
    return 5


def _heuristic_quality(results: list[dict]) -> int:
    successes = sum(1 for r in results if r.get("success"))
    rate = successes / max(len(results), 1)

    avg_out_len = 0
    for r in results:
        out = r.get("output", "")
        avg_out_len += len(out)
    avg_out_len = avg_out_len // max(len(results), 1)

    score = int(rate * 6) + 1
    if avg_out_len > 200:
        score = min(score + 1, 10)
    if avg_out_len > 500:
        score = min(score + 1, 10)

    return max(1, min(10, score))


def _compute_overall(
    success_rate: float,
    avg_tokens: int,
    latency: float,
    quality: int,
) -> float:
    """
    Weighted composite: higher is better.
      success_rate * 40  (max 40)
      quality * 4        (max 40)
      token efficiency   (max 10, lower tokens = higher)
      speed bonus        (max 10, lower latency = higher)
    """
    sr_component = success_rate * 40
    q_component = quality * 4

    token_component = max(0, 10 - (avg_tokens / 500))
    speed_component = max(0, 10 - latency)

    return sr_component + q_component + token_component + speed_component


def format_metrics_row(iteration: int, metrics: dict, improved: bool) -> str:
    flag = " [+]" if improved else " [x]"
    return (
        f"| {iteration:<4} | {metrics['success_rate']:<12.3f} | "
        f"{metrics['avg_tokens']:<10} | {metrics['latency_seconds']:<7.1f} | "
        f"{metrics['quality_score']:<7} | {metrics['overall_score']:<9.2f}{flag} |"
    )


TABLE_HEADER = (
    "+------+--------------+------------+---------+---------+-------------+\n"
    "| Iter | success_rate | avg_tokens | latency | quality | overall     |\n"
    "+------+--------------+------------+---------+---------+-------------+"
)
TABLE_FOOTER = (
    "+------+--------------+------------+---------+---------+-------------+"
)
