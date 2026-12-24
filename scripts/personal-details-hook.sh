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

# Another hook of the same kind, kept beside this one, runs first (DEV-B25). A push's
# lines come on standard input, which can be read once: each of the two gets a copy.
other="$0.local"
if [[ -e "$other" || -L "$other" ]]; then
    if [[ ! -x "$other" ]]; then
        echo "$(basename "$other") is not executable, so nothing was checked" >&2
        exit 1
    fi
    input=""
    # The `x` keeps the last line break, which `$(...)` would drop.
    [[ $mode == push ]] && input=$(cat; echo x) && input=${input%x*}
    if ! "$other" "$@" < <(printf '%s' "$input"); then
        echo "refused by $(basename "$other")" >&2
        exit 1
    fi
    exec < <(printf '%s' "$input")
fi

# git runs a hook at the top of the work tree. The folder alone is no proof that the
# package is there: git keeps it, with Python's compiled files, on a branch without it.
if [[ -f src/homespeaker/personal_details/__main__.py ]]; then
    exec uv run python -m homespeaker.personal_details "$mode" "$@"
fi

# A branch without the package (work trees share the hooks): run the copy beside them.
hooks=$(cd "$(dirname "$0")" && pwd) || exit 2
PYTHONPATH="$hooks" exec uv run --no-project --python 3.14 python -P -m personal_details "$mode" "$@"
