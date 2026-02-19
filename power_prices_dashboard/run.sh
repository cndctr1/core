#!/usr/bin/env bash
# ============================================
# US Power Prices Dashboard - Startup Script
# ============================================
#
# Usage:
#   ./run.sh                          # Start with demo data
#   EIA_API_KEY=xxx ./run.sh          # Start with live EIA data
#
# Environment Variables:
#   EIA_API_KEY       - Free API key from https://www.eia.gov/opendata/register.php
#   DASHBOARD_HOST    - Host to bind to (default: 0.0.0.0)
#   DASHBOARD_PORT    - Port to listen on (default: 8050)
#   REFRESH_INTERVAL  - Data refresh interval in seconds (default: 300)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "========================================="
echo "  US Power Prices Dashboard"
echo "========================================="
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed."
    exit 1
fi

# Install dependencies if needed
if ! python3 -c "import aiohttp" 2>/dev/null; then
    echo "Installing dependencies..."
    pip install -r requirements.txt
    echo ""
fi

# Check for API key
if [ -z "${EIA_API_KEY:-}" ]; then
    echo "NOTE: No EIA_API_KEY set. Running in demo mode."
    echo "  Get a free key at: https://www.eia.gov/opendata/register.php"
    echo "  Then run: EIA_API_KEY=your_key ./run.sh"
    echo ""
fi

PORT="${DASHBOARD_PORT:-8050}"
echo "Starting dashboard on http://localhost:${PORT}"
echo "Press Ctrl+C to stop."
echo ""

python3 app.py
