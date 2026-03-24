"""
OpenViking CLI wrappers for Prometheus Lab.
All operations go through `ov` subprocess calls.
"""

import subprocess
import json
import logging
import os
from datetime import datetime

log = logging.getLogger("prometheus.ov")

CACHE_DIR = os.path.expanduser("~/.hermes/skills/prometheus-lab/.cache")


def _run_ov(args: list[str], timeout: int = 30) -> tuple[bool, str]:
    cmd = ["ov"] + args
    log.debug("ov %s", " ".join(args))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            log.warning("ov failed (rc=%d): %s", r.returncode, r.stderr.strip())
            return False, r.stderr.strip()
        return True, r.stdout.strip()
    except FileNotFoundError:
        log.error("ov CLI not found — is OpenViking installed?")
        return False, "ov not found"
    except subprocess.TimeoutExpired:
        log.error("ov timed out after %ds", timeout)
        return False, "timeout"


def check_server() -> bool:
    ok, out = _run_ov(["status"])
    if ok and "running" in out.lower():
        return True
    log.warning("OpenViking server not running, attempting start...")
    try:
        subprocess.Popen(
            ["openviking-server"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        log.error("openviking-server binary not found")
        return False
    import time
    time.sleep(3)
    ok, out = _run_ov(["status"])
    return ok and "running" in out.lower()


def add_memory(path: str, data: dict) -> bool:
    payload = json.dumps(data, default=str)
    ok, out = _run_ov(["add-memory", path, payload])
    if not ok:
        _fallback_write(path, data)
    return ok


def get_tree(path: str, depth: int = 3) -> str:
    ok, out = _run_ov(["tree", path, "-L", str(depth)])
    if ok:
        return out
    return f"(tree unavailable for {path})"


def find_memory(query: str, uri: str = "viking://agent/memories/") -> str:
    ok, out = _run_ov(["find", query, "--uri", uri])
    if ok:
        return out
    return ""


def add_resource(uri_or_path: str) -> bool:
    ok, _ = _run_ov(["add-resource", uri_or_path], timeout=120)
    return ok


def ls(path: str) -> str:
    ok, out = _run_ov(["ls", path])
    return out if ok else ""


def grep(pattern: str, uri: str) -> str:
    ok, out = _run_ov(["grep", pattern, "--uri", uri])
    return out if ok else ""


def store_evolution_log(goal: str, iteration: int, metrics: dict) -> bool:
    ts = datetime.utcnow().isoformat()
    entry = {
        "goal": goal,
        "iteration": iteration,
        "timestamp": ts,
        **metrics,
    }
    path = f"viking://agent/memories/evolution-log/{goal}/iter-{iteration}"
    return add_memory(path, entry)


def store_skill_version(goal: str, version: int, content: str) -> bool:
    path = f"viking://agent/skills/{goal}-v{version}"
    ok, _ = _run_ov(["add-resource", path, "--content", content], timeout=60)
    if not ok:
        _fallback_write(f"skills/{goal}-v{version}", {"content": content})
    return ok


def extract_long_term_memory() -> bool:
    ok, out = _run_ov(["extract-memory"], timeout=60)
    if ok:
        log.info("Long-term memory extraction complete")
    return ok


def _fallback_write(key: str, data: dict):
    os.makedirs(CACHE_DIR, exist_ok=True)
    safe_key = key.replace("://", "_").replace("/", "_")
    path = os.path.join(CACHE_DIR, f"{safe_key}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)
    log.info("Fallback: wrote to %s", path)
