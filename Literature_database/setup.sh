#!/bin/bash
# LitMind — Python environment setup
# Installs the Python dependencies needed by the update pipeline
# (process_articles.py, check_duplicates.py, enrich_citations.py, build_fulltext_index.py).
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "LitMind — Python setup"
echo "─────────────────────────"

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ Python 3 not found."
  echo ""
  echo "  Install it from https://www.python.org/downloads/"
  echo "  or, if you use Homebrew:  brew install python3"
  echo ""
  echo "  Then run this script again: ./setup.sh"
  exit 1
fi

PYTHON_VERSION="$(python3 --version 2>&1)"
echo "✓ Found $PYTHON_VERSION"

echo "Installing dependencies from requirements.txt…"
if ! python3 -m pip install --user -r "$SCRIPT_DIR/requirements.txt"; then
  echo "--user install failed, retrying without it…"
  python3 -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi

echo ""
echo "✓ Setup complete. You can now use the Update Library feature in LitMind."
