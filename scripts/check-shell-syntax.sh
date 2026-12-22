#!/bin/bash
# Parse every .sh file with `bash -n` (DEV-B3). Prints each broken file and
# exits 1 if any fails to parse. Arguments: folders to search (default:
# scripts and config).
set -u

status=0
folders=("$@")
if [[ ${#folders[@]} -eq 0 ]]; then
    folders=(scripts config)
fi

while IFS= read -r -d '' file; do
    if ! output=$(bash -n "$file" 2>&1); then
        echo "Syntax error in $file:"
        echo "$output"
        status=1
    fi
done < <(find "${folders[@]}" -name '*.sh' -type f -print0)

exit "$status"
