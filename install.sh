#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$REPO_ROOT/plugins/lumiacgn-themes"
TARGET_ROOT="$HOME/.gemini/config/plugins"
TARGET="$TARGET_ROOT/lumiacgn-themes"
LEGACY="$TARGET_ROOT/fumo-plush-themes"

mkdir -p "$TARGET_ROOT"
rm -rf "$TARGET"
cp -R "$SOURCE" "$TARGET"

if [ -d "$LEGACY" ]; then
  rm -rf "$LEGACY"
  echo "Removed legacy plugin folder: $LEGACY"
fi

echo "Installed LumiACGN Themes to: $TARGET"
echo "Open Antigravity -> Settings > Appearance > Preset (or Plugins -> LumiACGN Themes) to apply."
