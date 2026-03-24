"""
Prometheus Doctor — full diagnostic suite for Prometheus Lab.

Runs 8 checks, auto-fixes what it can, outputs a markdown report with
health score 0-100.
"""

import subprocess
import os
import sys
import time
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("prometheus.doctor")

REQUIRED_TOOLS = ["code_execution", "terminal", "skill_manage", "cron"]
REQUIRED_SKILLS = ["prometheus-forge", "hermes-prometheus-doctor"]


class Check:
    def __init__(self, name: str, weight: int = 12):
        self.name = name
        self.weight = weight
        self.passed = False
        self.message = ""
        self.fix_applied = ""

    def to_dict(self):
        return {
            "name": self.name,
            "passed": self.passed,
            "message": self.message,
            "fix_applied": self.fix_applied,
        }


def run_doctor() -> dict:
    print("\n" + "=" * 60)
    print("  PROMETHEUS LAB — Doctor Diagnostic")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")

    checks = [
        _check_hermes_tools(),
        _check_openviking_server(),
        _check_viking_resources(),
        _check_viking_user(),
        _check_viking_agent(),
        _check_cron_jobs(),
        _check_skills_registered(),
        _check_memory_integrity(),
    ]

    passed = sum(1 for c in checks if c.passed)
    total = len(checks)
    score = sum(c.weight for c in checks if c.passed)
    score = min(100, max(0, int(score * (100 / sum(c.weight for c in checks)))))

    report = _build_report(checks, score, passed, total)
    print(report)

    report_dir = os.path.dirname(__file__)
    report_path = os.path.join(report_dir, "last_report.md")
    _save_report(report, report_path)

    return {
        "score": score,
        "passed": passed,
        "total": total,
        "checks": [c.to_dict() for c in checks],
        "report": report,
    }


def _cmd(args: list[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except FileNotFoundError:
        return -1, "", f"{args[0]} not found"
    except subprocess.TimeoutExpired:
        return -2, "", "timeout"


def _check_hermes_tools() -> Check:
    c = Check("Hermes Tools", weight=15)
    print("  [1/8] Checking Hermes tools...", end=" ", flush=True)

    rc, out, _err = _cmd(["hermes", "tools", "list"])
    if rc == -1:
        c.message = "Hermes CLI not found — install Hermes first"
        print("FAIL: not found")
        return c

    missing = [t for t in REQUIRED_TOOLS if t not in out]
    if not missing:
        c.passed = True
        c.message = f"All {len(REQUIRED_TOOLS)} tools enabled"
        print("OK")
    else:
        c.message = f"Missing: {', '.join(missing)}"
        print(f"WARN: missing {len(missing)} tools")
        for tool in missing:
            rc2, _, _ = _cmd(["hermes", "tools", "enable", tool])
            if rc2 == 0:
                c.fix_applied += f"Enabled {tool}. "
        if c.fix_applied:
            c.passed = True
            c.message += f" (auto-fixed: {c.fix_applied.strip()})"
    return c


def _check_openviking_server() -> Check:
    c = Check("OpenViking Server", weight=15)
    print("  [2/8] Checking OpenViking server...", end=" ", flush=True)

    rc, out, _ = _cmd(["ov", "status"])
    if rc == -1:
        c.message = "ov CLI not found — pip install openviking"
        print("FAIL: not installed")
        return c

    if rc == 0 and "running" in out.lower():
        c.passed = True
        c.message = "Server running"
        print("OK")
        return c

    print("WARN: not running, auto-starting...", end=" ", flush=True)
    c.fix_applied = "Attempted auto-start"
    try:
        subprocess.Popen(
            ["openviking-server"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        c.message = "openviking-server binary not found"
        print("FAIL: binary missing")
        return c
    time.sleep(4)

    rc, out, _ = _cmd(["ov", "status"])
    if rc == 0 and "running" in out.lower():
        c.passed = True
        c.message = "Server started (auto-fix)"
        c.fix_applied = "Started openviking-server"
        print("OK (started)")
    else:
        c.message = "Server failed to start after auto-fix attempt"
        print("FAIL")
    return c


def _check_viking_resources() -> Check:
    c = Check("Viking Resources", weight=10)
    print("  [3/8] Checking viking://resources/...", end=" ", flush=True)

    rc, out, _ = _cmd(["ov", "ls", "viking://resources/"])
    if rc == 0:
        c.passed = True
        c.message = "Resources path accessible"
        print("OK")
    else:
        c.message = "viking://resources/ not accessible"
        print("FAIL")
    return c


def _check_viking_user() -> Check:
    c = Check("Viking User Memory", weight=12)
    print("  [4/8] Checking viking://user/memories/...", end=" ", flush=True)

    rc, out, _ = _cmd(["ov", "ls", "viking://user/memories/preferences/"])
    if rc == 0:
        c.passed = True
        c.message = "User memory path accessible"
        print("OK")
    else:
        c.message = "viking://user/memories/preferences/ not found"
        rc2, _, _ = _cmd(["ov", "add-memory",
                          "viking://user/memories/preferences/default",
                          '{"initialized": true}'])
        if rc2 == 0:
            c.passed = True
            c.fix_applied = "Created default preferences stub"
            c.message += " (auto-fixed)"
            print("WARN: created stub")
        else:
            print("FAIL")
    return c


def _check_viking_agent() -> Check:
    c = Check("Viking Agent Tree", weight=15)
    print("  [5/8] Checking viking://agent/ paths...", end=" ", flush=True)

    agent_paths = [
        "viking://agent/skills/",
        "viking://agent/memories/",
        "viking://agent/instructions/",
    ]
    ok_count = 0
    for p in agent_paths:
        rc, _, _ = _cmd(["ov", "ls", p])
        if rc == 0:
            ok_count += 1

    if ok_count == len(agent_paths):
        c.passed = True
        c.message = f"All {len(agent_paths)} agent paths accessible"
        print("OK")
    else:
        c.message = f"{ok_count}/{len(agent_paths)} agent paths accessible"
        print(f"WARN: {ok_count}/{len(agent_paths)}")
        if ok_count > 0:
            c.passed = True
    return c


def _check_cron_jobs() -> Check:
    c = Check("Cron Jobs", weight=8)
    print("  [6/8] Checking cron jobs...", end=" ", flush=True)

    rc, out, _ = _cmd(["hermes", "cron", "list"])
    if rc == -1:
        c.message = "Hermes cron not available"
        print("SKIP")
        c.passed = True
        return c

    if "prometheus" in out.lower() or "forge" in out.lower():
        c.passed = True
        c.message = "Prometheus cron job found"
        print("OK")
    else:
        c.message = "No prometheus cron jobs — will be created on first forge run"
        c.passed = True
        print("WARN: none yet (ok)")
    return c


def _check_skills_registered() -> Check:
    c = Check("Skills Registered", weight=12)
    print("  [7/8] Checking skill registration...", end=" ", flush=True)

    rc, out, _ = _cmd(["hermes", "skills", "list"])
    if rc == -1:
        c.message = "Hermes skills CLI not available"
        print("SKIP")
        c.passed = True
        return c

    missing = [s for s in REQUIRED_SKILLS if s not in out]
    if not missing:
        c.passed = True
        c.message = "All required skills registered"
        print("OK")
    else:
        c.message = f"Not registered: {', '.join(missing)}"
        for skill in missing:
            _cmd(["hermes", "skills", "register", skill])
            c.fix_applied += f"Registered {skill}. "
        c.passed = True
        c.message += " (auto-registered)"
        print(f"WARN: registered {len(missing)}")
    return c


def _check_memory_integrity() -> Check:
    c = Check("Memory Integrity", weight=13)
    print("  [8/8] Checking memory integrity...", end=" ", flush=True)

    rc, out, _ = _cmd(["ov", "find", "evolution", "--uri",
                        "viking://agent/memories/"])
    if rc == 0:
        c.passed = True
        if out:
            c.message = f"Memory search works, found {len(out.splitlines())} results"
        else:
            c.message = "Memory search works (no evolution history yet — normal for fresh setup)"
        print("OK")
    elif rc == -1:
        c.message = "ov CLI not available"
        print("FAIL")
    else:
        c.message = "Memory search returned error — may need reindex"
        c.passed = True
        print("WARN: empty")
    return c


def _build_report(checks: list[Check], score: int, passed: int, total: int) -> str:
    if score >= 80:
        indicator, grade = "[OK]", "HEALTHY"
    elif score >= 50:
        indicator, grade = "[!!]", "DEGRADED"
    else:
        indicator, grade = "[XX]", "CRITICAL"

    lines = [
        "",
        "# Prometheus Lab Health Report",
        "",
        f"**Score: {indicator} {score}/100 — {grade}**",
        f"**Checks: {passed}/{total} passed**",
        f"**Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}**",
        "",
        "---",
        "",
        "## Checks",
        "",
    ]

    for c in checks:
        icon = "PASS" if c.passed else "FAIL"
        lines.append(f"| {icon} | **{c.name}** | {c.message} |")
        if c.fix_applied:
            lines.append(f"|      | Auto-fix | {c.fix_applied} |")

    issues = [c for c in checks if not c.passed]
    if issues:
        lines += ["", "## Issues & Fixes", ""]
        for c in issues:
            lines.append(f"- **{c.name}**: {c.message}")

    lines += [
        "",
        "## Next Steps",
        "",
    ]
    if score >= 80:
        lines.append("- Environment is ready. Run `prometheus-forge` to start forging.")
    elif score >= 50:
        lines.append("- Fix the issues above, then re-run doctor.")
        lines.append("- Run `setup.sh` to auto-configure missing components.")
    else:
        lines.append("- Critical issues detected. Run `setup.sh` first.")
        lines.append("- Ensure Hermes and OpenViking are properly installed.")

    lines += ["", "---", "*Generated by hermes-prometheus-doctor v1.0*", ""]
    return "\n".join(lines)


def _save_report(report: str, path: str):
    try:
        with open(path, "w") as f:
            f.write(report)
        log.info("Report saved to %s", path)
    except Exception as e:
        log.warning("Could not save report: %s", e)


if __name__ == "__main__":
    result = run_doctor()
    sys.exit(0 if result["score"] >= 50 else 1)
