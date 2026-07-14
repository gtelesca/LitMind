#!/bin/bash
# LitMind — Uninstaller
# Removes the app and its saved settings (API key, library folder path).
# Your library data (PDFs, database, full-text index) is NEVER deleted
# without your explicit confirmation.
set -e

echo "LitMind — Uninstall"
echo "────────────────────"

# 1. Quit the app if it's running
osascript -e 'quit app "LitMind"' 2>/dev/null || true
sleep 1

# 2. Read the library folder path from the saved config, before removing it
CONFIG="$HOME/Library/Application Support/litmind/config.json"
LIBRARY_FOLDER=""
if [ -f "$CONFIG" ]; then
  LIBRARY_FOLDER=$(python3 -c "
import json
try:
    print(json.load(open('$CONFIG')).get('folderPath', ''))
except Exception:
    pass
" 2>/dev/null || true)
fi

# 3. Remove the app
if [ -d "/Applications/LitMind.app" ]; then
  rm -rf "/Applications/LitMind.app"
  echo "✓ Removed /Applications/LitMind.app"
else
  echo "  LitMind.app was not installed in /Applications"
fi

# 4. Remove saved settings (API key, folder path, window state)
if [ -d "$HOME/Library/Application Support/litmind" ]; then
  rm -rf "$HOME/Library/Application Support/litmind"
  echo "✓ Removed saved settings"
fi
if [ -d "$HOME/Library/Saved Application State/com.giovannitelesca.litmind.savedState" ]; then
  rm -rf "$HOME/Library/Saved Application State/com.giovannitelesca.litmind.savedState"
fi

# 5. Library data (PDFs + database) is only deleted with explicit confirmation
if [ -n "$LIBRARY_FOLDER" ] && [ -d "$LIBRARY_FOLDER" ]; then
  echo ""
  echo "Your library folder is still on disk:"
  echo "  $LIBRARY_FOLDER"
  echo "It contains your PDFs, database (CSV) and full-text index."
  echo ""
  read -p "Delete it too? This cannot be undone. Type 'yes' to delete, anything else to keep it: " CONFIRM || true
  if [ "$CONFIRM" = "yes" ]; then
    rm -rf "$LIBRARY_FOLDER"
    echo "✓ Deleted $LIBRARY_FOLDER"
  else
    echo "  Kept — your data is safe at: $LIBRARY_FOLDER"
  fi
fi

echo ""
echo "✓ Uninstall complete."
read -p "Press Enter to close this window..." || true
