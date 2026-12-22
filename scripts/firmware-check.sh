#!/usr/bin/env bash
# Validate the speaker's firmware configuration with the example secrets
# (DEV-B10). It compiles nothing. Run it with: make firmware-check
set -euo pipefail

firmware="$(cd "$(dirname "${BASH_SOURCE[0]}")/../firmware" && pwd)"

# Check a copy, so that a developer's own secrets.yaml is neither read nor changed.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp "$firmware/speaker.yaml" "$firmware"/*.h "$work/"
cp "$firmware/secrets.example.yaml" "$work/secrets.yaml"

# --locked: fail if firmware/uv.lock is out of date with firmware/pyproject.toml.
uv run --project "$firmware" --locked esphome config "$work/speaker.yaml"
