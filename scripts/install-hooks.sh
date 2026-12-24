#!/bin/bash
# Install this clone's git hooks: those of .pre-commit-config.yaml and the check for
# personal details. Run it from the clone (`make hooks`); a second run refreshes them.
set -euo pipefail

source_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
marker="personal-details-hook"
names=(commit-msg pre-push)
hooks=$(git rev-parse --git-path hooks)

for name in "${names[@]}"; do
    hook="$hooks/$name"
    if [[ -e "$hook" || -L "$hook" ]] && ! grep -q "$marker" "$hook"; then
        echo "A $name hook of another kind is at $hook." >&2
        echo "Rename it to $name.local, which runs before the check, then run this again." >&2
        exit 1
    fi
done

uv run pre-commit install

mkdir -p "$hooks"
# The copy of the package is what a work tree without it runs.
rm -rf "$hooks/personal_details"
mkdir "$hooks/personal_details"
cp "$source_root"/src/homespeaker/personal_details/*.py "$hooks/personal_details/"
for name in "${names[@]}"; do
    cp "$source_root/scripts/personal-details-hook.sh" "$hooks/$name"
    chmod +x "$hooks/$name"
    echo "installed the check for personal details as $hooks/$name"
done
