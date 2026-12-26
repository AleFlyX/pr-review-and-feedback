#!/bin/sh
# Offline by default. --setup downloads pinned external review tools into this clone.
set -eu
cd "$(dirname "$0")/.."
base="$PWD/.local/acceptance-tools"
case "${1:-}" in
  "") exec python3 -B -m unittest discover -s tests -q ;;
  --setup|--external) ;;
  *) echo 'usage: sh tools/check_skills.sh [--setup|--external]' >&2; exit 2 ;;
esac
umask 077
tool() {
  path="$base/$1"
  if [ "$mode" = --setup ] && [ ! -e "$path" ]; then
    git init -q "$path"
    git -C "$path" sparse-checkout set --cone "$3"
    git -C "$path" fetch --depth=1 --filter=blob:none "https://github.com/$2.git" "$4"
    git -C "$path" checkout -q --detach "$4"
  fi
  if [ ! -d "$path/.git" ] || [ "$(git -C "$path" rev-parse HEAD)" != "$4" ] ||
      [ -n "$(git -C "$path" status --porcelain)" ]; then
    echo "Missing or modified tool $1. Check the private clone before using --setup." >&2
    exit 2
  fi
}
mode=$1
tool agentskills agentskills/agentskills skills-ref 83021e2be457a9b6679148719c1f6074f0ad975e
tool anthropic anthropics/skills skills/skill-creator 719bc4d770751e89b8937629f83a2f87bcdef070
tool openai openai/plugins plugins/plugin-eval e9ae26d8afef9899c8e7cf6b3d50b1755d337cf3
bin="$base/env/bin"
if [ "$mode" = --setup ]; then
  if [ ! -d "$base/env" ]; then
    uv venv --python 3.11 "$base/env"
  fi
  uv pip install --python "$bin/python" "$base/agentskills/skills-ref" pyyaml==6.0.3
fi
python3 -B -m unittest discover -s tests -q
reports="$base/reports"
mkdir -p "$reports"
for folder in "$PWD"/skills/*; do
  [ -f "$folder/SKILL.md" ] || continue
  echo "Checking ${folder##*/}"
  "$bin/skills-ref" validate "$folder"
  "$bin/python" -B "$base/anthropic/skills/skill-creator/scripts/quick_validate.py" "$folder"
  report="$reports/${folder##*/}.md"
  node "$base/openai/plugins/plugin-eval/scripts/plugin-eval.js" analyze "$folder" --format markdown > "$report"
  head -n 9 "$report"
done
echo 'Review advisory diagnostics under .local/acceptance-tools/reports/ before behavior trials.'
