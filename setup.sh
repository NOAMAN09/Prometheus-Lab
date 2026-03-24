#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"

echo "=============================================="
echo "  Prometheus Lab — Setup"
echo "=============================================="
echo ""

# --- 1. Install OpenViking ---
echo "[1/6] Checking OpenViking..."
if command -v ov &>/dev/null && command -v openviking-server &>/dev/null; then
    echo "  [OK] ov $(ov --version 2>/dev/null | head -1) already installed"
else
    echo "  Installing OpenViking..."
    if command -v cargo &>/dev/null; then
        cargo install --git https://github.com/volcengine/OpenViking ov_cli 2>/dev/null \
            && echo "  [OK] Installed via cargo" \
            || echo "  [!] cargo install failed"
    else
        mkdir -p "$HOME/.local/bin"
        curl -fsSL https://raw.githubusercontent.com/volcengine/OpenViking/main/crates/ov_cli/install.sh 2>/dev/null | sed 's|INSTALL_DIR="/usr/local/bin"|INSTALL_DIR="$HOME/.local/bin"|' | bash \
            && echo "  [OK] Installed via install script" \
            || pip3 install openviking --upgrade --quiet --break-system-packages 2>/dev/null \
            || echo "  [FAIL] Could not install. See: https://github.com/volcengine/OpenViking#installation"
    fi
fi

# --- 2. Start OpenViking server ---
echo "[2/6] Starting OpenViking server..."
OV_CONF="${OPENVIKING_CONFIG_FILE:-$HOME/.openviking/ov.conf}"
if ! command -v openviking-server &>/dev/null; then
    echo "  [!] openviking-server not found — install openviking first"
elif [ ! -f "$OV_CONF" ]; then
    echo "  [!] Config missing: $OV_CONF"
    echo "      Creating blank config for now."
    mkdir -p "$(dirname "$OV_CONF")"
    touch "$OV_CONF"
elif ov status 2>/dev/null | grep -qi "running"; then
    echo "  [OK] Already running"
else
    nohup openviking-server >/dev/null 2>&1 &
    sleep 3
    if ov status 2>/dev/null | grep -qi "running"; then
        echo "  [OK] Server started"
    else
        echo "  [!] Server failed to start — check $OV_CONF and logs"
    fi
fi

# --- 3. Enable Hermes tools ---
echo "[3/6] Enabling Hermes tools..."
if command -v hermes &>/dev/null; then
    TOOLS="code_execution terminal skill_manage cron"
    for tool in $TOOLS; do
        if hermes tools list 2>/dev/null | grep -q "$tool"; then
            echo "  [OK] $tool (already enabled)"
        else
            hermes tools enable "$tool" 2>/dev/null \
                && echo "  [OK] $tool (enabled)" \
                || echo "  [!] $tool (failed to enable)"
        fi
    done
else
    echo "  [!] hermes not found — skipping tool setup"
fi

# --- 4. Register skills ---
echo "[4/6] Registering skills..."
SKILL_BASE="$(pwd)"

if command -v hermes &>/dev/null; then
    SKILLS_LIST=$(hermes skills list 2>/dev/null || true)

    if echo "$SKILLS_LIST" | grep -q "prometheus-forge"; then
        echo "  [OK] prometheus-forge (already registered)"
    else
        hermes skills register prometheus-forge --path "$SKILL_BASE/prometheus-forge" 2>/dev/null \
            && echo "  [OK] prometheus-forge (registered)" \
            || echo "  [!] prometheus-forge (register manually if needed)"
    fi

    if echo "$SKILLS_LIST" | grep -q "hermes-prometheus-doctor"; then
        echo "  [OK] hermes-prometheus-doctor (already registered)"
    else
        hermes skills register hermes-prometheus-doctor --path "$SKILL_BASE/hermes-prometheus-doctor" 2>/dev/null \
            && echo "  [OK] hermes-prometheus-doctor (registered)" \
            || echo "  [!] hermes-prometheus-doctor (register manually if needed)"
    fi
else
    echo "  [!] hermes not found — skipping skill registration"
fi

# --- 5. Initialize OpenViking paths ---
echo "[5/6] Initializing viking:// paths..."
if command -v ov &>/dev/null && ov status 2>/dev/null | grep -qi "running"; then
    if ov ls "viking://user/memories/preferences/" 2>/dev/null | grep -q .; then
        echo "  [OK] user/memories (exists)"
    else
        ov add-memory "viking://user/memories/preferences/default" '{"initialized": true}' 2>/dev/null \
            && echo "  [OK] user/memories (created)" || echo "  [!] user/memories"
    fi

    if ov ls "viking://agent/memories/" 2>/dev/null | grep -q .; then
        echo "  [OK] agent/memories (exists)"
    else
        ov add-memory "viking://agent/memories/setup" '{"setup_at": "'$(date -u +%Y-%m-%dT%H:%M:%S)'"}' 2>/dev/null \
            && echo "  [OK] agent/memories (created)" || echo "  [!] agent/memories"
    fi

    if ov ls "viking://agent/instructions/" 2>/dev/null | grep -q .; then
        echo "  [OK] agent/instructions (exists)"
    else
        ov add-memory "viking://agent/instructions/default" '{"source": "prometheus-lab"}' 2>/dev/null \
            && echo "  [OK] agent/instructions (created)" || echo "  [!] agent/instructions"
    fi
else
    echo "  [!] ov not available or server not running — skipping path init"
fi

# --- 6. Run doctor ---
echo ""
echo "[6/6] Running initial diagnostics..."
echo ""
python3 "$SKILL_BASE/hermes-prometheus-doctor/doctor.py" || {
    echo "  [!] Doctor returned warnings — check report above"
}

echo ""
echo "=============================================="
echo "  Prometheus Lab setup complete!"
echo ""
echo "  Next steps:"
echo "    python3 prometheus-forge/forge_loop.py \"your-goal\""
echo "=============================================="

