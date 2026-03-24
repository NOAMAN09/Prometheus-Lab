"""
5 benchmark tasks for Prometheus Forge iterations.
Each task simulates a real agent workload via Hermes tools.
Returns dict with: success (bool), tokens (int), latency (float), output (str)
"""

import subprocess
import time
import json
import logging

log = logging.getLogger("prometheus.bench")


def _hermes_exec(prompt: str, timeout: int = 30) -> tuple[bool, str, int]:
    try:
        r = subprocess.run(
            ["hermes", "code_execution", "--inline", prompt],
            capture_output=True, text=True, timeout=timeout,
        )
        output = r.stdout.strip() if r.returncode == 0 else r.stderr.strip()
        ok = r.returncode == 0 and len(output) > 10
        token_est = len(prompt.split()) + len(output.split())
        return ok, output, token_est
    except Exception as e:
        return False, str(e), len(prompt.split())


def task_generate_viral_tweet() -> dict:
    prompt = (
        "Write a viral tweet (under 280 chars) about AI agents that are "
        "self-improving. Make it witty, include a hook, and end with a CTA. "
        "Output ONLY the tweet text."
    )
    start = time.time()
    ok, output, tokens = _hermes_exec(prompt)

    success = ok and 20 < len(output) <= 300
    return {
        "task": "generate_viral_tweet",
        "success": success,
        "tokens": tokens,
        "latency": round(time.time() - start, 2),
        "output": output,
    }


def task_research_climate_policy() -> dict:
    prompt = (
        "Summarize 3 key climate policy initiatives relevant to Patna, India "
        "in 2025-2026. For each, give: name, status, and one-sentence impact. "
        "Format as a numbered list."
    )
    start = time.time()
    ok, output, tokens = _hermes_exec(prompt, timeout=45)

    has_items = output.count("1.") >= 1 or output.count("1)") >= 1
    success = ok and has_items and len(output) > 100
    return {
        "task": "research_climate_policy",
        "success": success,
        "tokens": tokens,
        "latency": round(time.time() - start, 2),
        "output": output,
    }


def task_code_simple_api() -> dict:
    prompt = (
        "Write a minimal Python FastAPI app with two endpoints: "
        "GET /health returns {\"status\": \"ok\"}, and "
        "POST /echo returns the request body back. "
        "Output ONLY the Python code, no explanation."
    )
    start = time.time()
    ok, output, tokens = _hermes_exec(prompt, timeout=30)

    has_fastapi = "fastapi" in output.lower() or "FastAPI" in output
    has_endpoints = "/health" in output and "/echo" in output
    success = ok and has_fastapi and has_endpoints
    return {
        "task": "code_simple_api",
        "success": success,
        "tokens": tokens,
        "latency": round(time.time() - start, 2),
        "output": output,
    }


def task_analyze_user_memory() -> dict:
    prompt = (
        "Given this user memory snippet:\n"
        "  - prefers dark mode\n"
        "  - codes in Python and TypeScript\n"
        "  - timezone: IST (UTC+5:30)\n"
        "  - dislikes verbose explanations\n\n"
        "Generate a JSON object with keys: coding_langs (list), timezone, "
        "ui_preference, communication_style. Output ONLY valid JSON."
    )
    start = time.time()
    ok, output, tokens = _hermes_exec(prompt)

    success = False
    if ok:
        try:
            parsed = json.loads(output.strip().strip("`").strip())
            success = "coding_langs" in parsed or "timezone" in parsed
        except (json.JSONDecodeError, ValueError):
            for line in output.split("\n"):
                line = line.strip().strip("`")
                if line.startswith("{"):
                    try:
                        parsed = json.loads(line)
                        success = "coding_langs" in parsed
                        break
                    except Exception:
                        pass

    return {
        "task": "analyze_user_memory",
        "success": success,
        "tokens": tokens,
        "latency": round(time.time() - start, 2),
        "output": output,
    }


def task_create_image_prompt() -> dict:
    prompt = (
        "Create a detailed DALL-E/Midjourney prompt for: "
        "\"a futuristic lab where AI agents are forging new skills\". "
        "Include style, lighting, mood, camera angle. "
        "Output ONLY the image prompt, under 200 words."
    )
    start = time.time()
    ok, output, tokens = _hermes_exec(prompt)

    word_count = len(output.split())
    success = ok and 20 < word_count < 250
    return {
        "task": "create_image_prompt",
        "success": success,
        "tokens": tokens,
        "latency": round(time.time() - start, 2),
        "output": output,
    }


ALL_TASKS = [
    task_generate_viral_tweet,
    task_research_climate_policy,
    task_code_simple_api,
    task_analyze_user_memory,
    task_create_image_prompt,
]


def run_all_benchmarks() -> list[dict]:
    print(f"\n[*] Running {len(ALL_TASKS)} benchmark tasks...")
    results = []
    for i, task_fn in enumerate(ALL_TASKS, 1):
        name = task_fn.__name__.replace("task_", "")
        print(f"  [{i}/{len(ALL_TASKS)}] {name}...", end=" ", flush=True)
        try:
            result = task_fn()
            status = "PASS" if result["success"] else "FAIL"
            print(f"{status} ({result['latency']}s)")
            results.append(result)
        except Exception as e:
            print(f"ERROR: {e}")
            results.append({
                "task": name,
                "success": False,
                "tokens": 0,
                "latency": 0.0,
                "output": str(e),
            })
    return results
