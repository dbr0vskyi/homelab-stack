#!/bin/bash

# Stores the home's position in .env (docs/specs/home-position-entry.spec.md).
#
# The position is a secret. No program gets it as an argument: everything that
# holds it is handled with Bash's own builtins. It also avoids here-strings and
# here-documents, which Bash 3.2 writes to a temporary file.

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

store_home_position() {
    # `bash -x` would print the position.
    { set +x; } 2>/dev/null
    # Bytes, not characters: .env is copied as it is, and [0-9] is ASCII only.
    LC_ALL=C

    if [[ ! -f "$ENV_FILE" ]]; then
        die "No $ENV_FILE: create it with './scripts/setup.sh env', then run this again"
    fi
    [[ -r "$ENV_FILE" ]] || die "$ENV_FILE cannot be read"

    # Global, so that the cleanup can see them.
    _position_temp=""
    _position_terminal=""
    # EXIT only: Bash also runs it when a signal ends the script, and Bash 3.2
    # would hold back a trap on INT, TERM or HUP while `read` waits.
    trap _position_cleanup EXIT

    local position target content
    _position_ask
    _position_validate
    _position_find_target
    _position_new_content
    _position_write

    log_success "The home's position is stored in $ENV_FILE."
    # Not `setup.sh services`: that also recreates the database and Tailscale,
    # which carries the remote access to the server.
    echo "The gateway, telegram and brain services use it once they are recreated."
    echo "Run the command of each that runs:"
    local service
    for service in gateway telegram brain; do
        echo "  docker compose --profile $service up -d --force-recreate $service"
    done
}

_position_cleanup() {
    [[ -z "$_position_temp" ]] || rm -f "$_position_temp" || true
    [[ -z "$_position_terminal" ]] || stty "$_position_terminal" 2>/dev/null || true
}

# Sets `position` to the first line of the input, not shown at a terminal.
_position_ask() {
    if [[ -t 0 ]]; then
        _position_terminal=$(stty -g)
        # Before the prompt, so that nothing typed early is shown.
        stty -echo
    fi
    printf 'latitude, longitude: '
    # A last line without a line end makes `read` fail, with the line read.
    IFS= read -r position || true
    if [[ -n "$_position_terminal" ]]; then
        stty "$_position_terminal"
    fi
    printf '\n'
}

# Turns the answer in `position` into `latitude,longitude`, or ends the script.
_position_validate() {
    local pattern='^ *([+-]?[0-9]+(\.[0-9]+)?) *, *([+-]?[0-9]+(\.[0-9]+)?) *$'
    local refusal="Expected a latitude from -90 to 90 and a longitude from -180 to 180"
    refusal+=" with a comma between them. $ENV_FILE is unchanged."

    [[ "$position" =~ $pattern ]] || die "$refusal"
    local latitude="${BASH_REMATCH[1]}"
    local longitude="${BASH_REMATCH[3]}"
    _position_within "$latitude" 90 || die "$refusal"
    _position_within "$longitude" 180 || die "$refusal"
    position="$latitude,$longitude"
}

# Whether the number $1 is from -$2 to $2. Bash has no decimal numbers, so the
# whole part is compared as an integer and the fraction as text.
_position_within() {
    local number="${1#[+-]}"
    local whole="${number%%.*}"
    local fraction="${number#"$whole"}"
    while [[ "$whole" == 0?* ]]; do
        whole="${whole#0}"
    done
    # A longer one could overflow Bash's integers.
    ((${#whole} <= 3)) || return 1
    # 10# reads the digits as decimal, not octal.
    ((10#$whole < $2)) && return 0
    ((10#$whole == $2)) && [[ "$fraction" != *[1-9]* ]]
}

# Sets `target` to the file to change: .env, or what it links to.
_position_find_target() {
    target="$ENV_FILE"
    local link
    while [[ -L "$target" ]]; do
        link=$(readlink "$target")
        if [[ "$link" == /* ]]; then
            target="$link"
        else
            target="$(dirname "$target")/$link"
        fi
    done
    # Bash cannot keep a NUL byte in a variable.
    tr -d '\000' <"$target" | cmp -s - "$target" ||
        die "$ENV_FILE holds a NUL byte: remove it first. $ENV_FILE is unchanged."
}

# Sets `content` to the text of `target` with one entry of the position, in the
# place of the last one. Every other byte stays.
_position_new_content() {
    local lines=() line last_end=$'\n'
    while true; do
        if ! IFS= read -r line; then
            # Nothing left, or a last line without a line end.
            if [[ -n "$line" ]]; then
                lines+=("$line")
                last_end=""
            fi
            break
        fi
        lines+=("$line")
    done <"$target"

    local mark=$'\xef\xbb\xbf' bom=""
    if [[ "${lines[0]}" == "$mark"* ]]; then
        bom="$mark"
        lines[0]="${lines[0]#"$mark"}"
    fi

    # An assignment: `name`, `name=value` or `name: value`, maybe after `export`.
    local assignment="^[[:space:]]*(export[[:space:]]+)?('[^']*'|[^=:#[:space:]]+)[[:space:]]*([#=:].*)?\$"
    local wanted='[Ss][Pp][Ee][Aa][Kk][Ee][Rr]_[Hh][Oo][Mm][Ee]_[Pp][Oo][Ss][Ii][Tt][Ii][Oo][Nn]'

    # `before` ends where the last entry found so far began; `after` follows it.
    local before="" after="" entry_end="" found=false
    local count=${#lines[@]} first=0 last end name rest i
    while ((first < count)); do
        last=$first
        name=""
        if [[ "${lines[first]}" =~ $assignment ]]; then
            name="${BASH_REMATCH[2]}"
            rest="${BASH_REMATCH[3]}"
            name="${name#\'}"
            name="${name%\'}"
            if [[ "$rest" == [=:]* ]]; then
                _position_find_last_line "${rest:1}"
            fi
        fi

        end=$'\n'
        if ((last == count - 1)); then
            end="$last_end"
        fi

        # $wanted is not quoted: it is a pattern.
        if [[ "$name" == $wanted ]]; then
            before+="$after"
            after=""
            found=true
            entry_end="$end"
            if [[ "$end" == $'\n' && "${lines[last]}" == *$'\r' ]]; then
                entry_end=$'\r\n'
            fi
        else
            for ((i = first; i < last; i++)); do
                after+="${lines[i]}"$'\n'
            done
            after+="${lines[last]}$end"
        fi
        first=$((last + 1))
    done

    if [[ "$found" == true ]]; then
        content="$bom$before"
        content+="SPEAKER_HOME_POSITION=$position$entry_end$after"
    else
        if [[ -n "$after" && "$after" != *$'\n' ]]; then
            after+=$'\n'
        fi
        content="$bom${after}SPEAKER_HOME_POSITION=$position"$'\n'
    fi
}

# For the value $1 on line `first`: sets `last` to the line its quote closes on.
# A backslash escapes the character after it, so a quote closes the value when
# an even number of backslashes stands directly before it, none included. The
# first such quote counts, if only white space and a comment follow it. Without
# a quote, with one that never closes or with more text after it, `last` stays:
# a mistyped quote must not take the lines after it into the entry.
_position_find_last_line() {
    local value="${1#"${1%%[![:space:]]*}"}"
    local quote="${value:0:1}"
    [[ "$quote" == '"' || "$quote" == "'" ]] || return 0

    local may_follow='^[[:space:]]*(#.*)?$'
    local j text="${value:1}" before backslashes
    for ((j = first; j < count; j++)); do
        if ((j > first)); then
            text="${lines[j]}"
        fi
        while [[ "$text" == *"$quote"* ]]; do
            before="${text%%"$quote"*}"
            text="${text#*"$quote"}"
            # What is left without everything up to the last other character.
            backslashes="${before##*[!\\]}"
            if ((${#backslashes} % 2 == 0)); then
                if [[ "$text" =~ $may_follow ]]; then
                    last=$j
                fi
                return 0
            fi
        done
    done
}

# Writes `content` to a new file beside `target` and renames it over `target`,
# so that .env always holds the whole old or the whole new text.
_position_write() {
    local failed="Could not write the new $ENV_FILE; it is unchanged."
    local read_only=false

    _position_temp=$(mktemp "$(dirname "$target")/.env.position.XXXXXX") || die "$failed"
    # The copy takes the mode and, where the account may set it, the owner.
    cp -p "$target" "$_position_temp" || die "$failed"
    if [[ ! -w "$_position_temp" ]]; then
        chmod u+w "$_position_temp" || die "$failed"
        read_only=true
    fi
    # In a subshell: after a failed write, Bash 3.2 can keep the text in its
    # buffer and print it later.
    (printf '%s' "$content") >"$_position_temp" || die "$failed"
    # Bash 3.2 does not report every failed write.
    printf '%s' "$content" | cmp -s - "$_position_temp" || die "$failed"
    if [[ "$read_only" == true ]]; then
        chmod u-w "$_position_temp" || die "$failed"
    fi
    mv -f "$_position_temp" "$target" || die "$failed"
    _position_temp=""
}
