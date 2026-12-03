#!/bin/sh
# Sync ~/.claude/skills symlinks to ~/.agents/skills.
# skill-list hash: aebdd4dd02753b186c280b1cc9e23b20e5b77ad854531d654e27b43a58d8358e  (update by re-running the audit; change triggers re-run)
set -eu
src="$HOME/.agents/skills"
dst="$HOME/.claude/skills"
[ -d "$src" ] || { echo "no $src, skipping"; exit 0; }
mkdir -p "$dst"
for entry in "$src"/*; do
    name=$(basename "$entry")
    target="$dst/$name"
    if [ -e "$target" ] || [ -L "$target" ]; then
        continue
    fi
    ln -s "../../.agents/skills/$name" "$target"
    echo "linked ~/.claude/skills/$name"
done
