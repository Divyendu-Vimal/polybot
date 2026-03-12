#!/bin/bash
# ═══════════════════════════════════════════════════════════
# POLYBOT - BTC 5m Polymarket Auto-Trader
# ═══════════════════════════════════════════════════════════

set -e

echo "╔══════════════════════════════════════════╗"
echo "║   POLYBOT - Polymarket Auto-Trader       ║"
echo "║   BTC 5m Up/Down Binary Markets          ║"
echo "╚══════════════════════════════════════════╝"

# ── Check Python ──
if command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
elif command -v python &> /dev/null; then
    PYTHON_CMD="python"
else
    echo "ERROR: Python is required."
    exit 1
fi

# ── Install dependencies ──
echo "[1/3] Installing Python dependencies..."
# Removed "backend" from the path as files are in root
pip install -r requirements.txt -q

# ── Set environment variables ──
export ADMIN_KEY="${ADMIN_KEY:-polybot2024}"
export PORT="${PORT:-5000}"

echo "[2/3] Configuration:"
echo "  • Admin Key: ${ADMIN_KEY}"
echo "  • API Port:  ${PORT}"
echo "  • Config:    $(pwd)/config.json"
echo "  • Trades:    $(pwd)/trades.json"

# ── Start bot ──
echo "[3/3] Starting bot server..."
echo ""
echo "Dashboard: Connect the React UI to http://localhost:${PORT}/api"
echo "Health:    http://localhost:${PORT}/api/health"
echo ""
echo "Press Ctrl+C to stop."
echo "─────────────────────────────────────────────"
$PYTHON_CMD bot.py

