#!/usr/bin/env bash
set -euo pipefail
echo "=== AI Video Studio V2 — Setup ==="

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp .env.example .env
  echo "Created .env from .env.example (all keys optional for free mode!)"
fi

echo ""
.venv/bin/python -m studio_v2.cli doctor
echo ""
echo "Setup complete! Generate your first demo video:"
echo "  .venv/bin/python quickstart.py"
