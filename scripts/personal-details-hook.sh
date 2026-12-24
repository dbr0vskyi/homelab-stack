#!/bin/bash
# personal-details-hook: refuses a commit or a push that holds a personal detail.
# scripts/install-hooks.sh copies this file into the clone's hooks folder as
# `commit-msg` and `pre-push`; the name it runs under says what to check.
set -u

case "$(basename "$0")" in
    commit-msg) mode=commit ;;
    pre-push) mode=push ;;
    *)
        echo "this hook runs as commit-msg or pre-push only" >&2
        exit 2
        ;;
esac

# git runs a hook at the top of the work tree. The folder alone is no proof that the
# package is there: git keeps it, with Python's compiled files, on a branch without it.
if [[ -f src/homespeaker/personal_details/__main__.py ]]; then
    exec uv run python -m homespeaker.personal_details "$mode" "$@"
fi

# A branch without the package (work trees share the hooks): run the copy beside them.
hooks=$(cd "$(dirname "$0")" && pwd) || exit 2
PYTHONPATH="$hooks" exec uv run --no-project --python 3.14 python -P -m personal_details "$mode" "$@"
