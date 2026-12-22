# ESPHome lives in a uv project of its own

Beside: `docs/adr/python-project-at-the-repository-root.adr.md`
Beside: `docs/adr/python-version-3-14.adr.md`
Beside: `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`

## Context

The speaker's firmware is built with ESPHome, and the repository has to pin its version (`docs/tasks/m5-speaker-firmware.task.md`, criterion 1). ESPHome is a Python package with exact pins of its own, and the repository's Python has one lock file. Where the pin lives decides how a developer, the firmware check and CI run ESPHome, so it is settled before they are written.

## Current state

The Python project requires Python `>=3.14,<3.15` and `pyyaml>=6.0.5` (`pyproject.toml`, lines 6 and 15), and `uv.lock` holds PyYAML 6.0.5 (`uv.lock`, lines 804-805). One uv project and lock at the root hold the project's Python (`docs/adr/python-project-at-the-repository-root.adr.md`), which targets 3.14 (`docs/adr/python-version-3-14.adr.md`). CI sets up uv and runs `uv sync --locked` before `make check` (`.github/workflows/ci.yml`, lines 25-30). Neither `pyproject.toml`, the `Makefile` nor the CI workflow installs ESPHome (`pyproject.toml`, `Makefile`, `.github/workflows/ci.yml`). ESPHome 2026.12.2 requires `PyYAML==6.0.4` and `aioesphomeapi==46.34.0` and allows Python 3.12 to 3.15 (https://pypi.org/pypi/esphome/2026.12.2/json). The connection between the gateway and the speaker is written for ESPHome 2026.12.2 (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`).

## Forces

- C1 (constraint): the repository pins the ESPHome version. Source: `docs/tasks/m5-speaker-firmware.task.md`, criterion 1
- C2 (constraint): the Python project installs with `uv sync --locked` and passes `make check` on Python 3.14. Source: `docs/specs/dev-checks.spec.md`, DEV-B1 and DEV-B5
- F1: a developer and CI should run the same tools, down to what ESPHome itself depends on
- F2: the gateway's dependencies and ESPHome's should move without waiting for each other
- F3: few tools and steps for someone learning Python
- F4: the tool that checks the firmware should also flash it and read its logs over USB on the owner's Mac

## Options considered

### A uv project of its own for the firmware

How it works: `firmware/pyproject.toml` pins `esphome==2026.12.2` and Python 3.13, `firmware/uv.lock` locks all of it, and commands run `uv run --project firmware --locked esphome`.
For: the lock holds ESPHome's whole tree (C1, F1); nothing is resolved together with the gateway (C2, F2); uv is already the tool, and ESPHome runs on the machine itself (F3, F4). Against: a second lock file and environment to keep up (F3).

### A dependency group in the root project

How it works: a `firmware` group pins ESPHome, and the project's floor for PyYAML goes down to 6.0.4.
For: one lock file (F3). Against: ESPHome's exact pins, `aioesphomeapi` among them, bind the gateway (F2), and each upgrade holds only while the project's requirements can bend to them (C2).

### `uvx` with the version written in the Makefile

How it works: the targets run `uvx --python 3.13 --from esphome==2026.12.2 esphome`.
For: no new file (F3). Against: only ESPHome is pinned, so the dependencies of its dependencies change from one day to the next (F1).

### ESPHome's Docker image

How it works: the targets run `ghcr.io/esphome/esphome:2026.12.2` with the firmware's folder mounted.
For: Python and every tool are pinned together (C1, F1, F2). Against: Docker Desktop passes no USB device to a container directly (https://docs.docker.com/desktop/troubleshoot-and-support/faqs/general/), so flashing and logs would need a second tool (F4).

## Decision

We will keep ESPHome in a uv project of its own in the firmware's folder, `firmware/`: its own `pyproject.toml` and `uv.lock`, `esphome==2026.12.2`, Python 3.13, run as `uv run --project firmware --locked esphome`.

## Decision rationale

C1 is met by the pin and its lock, C2 by leaving the root project as it is. F1 and F2 are met by resolving the two apart. F3 is given up a little, two lock files with one tool. F4 is met, as ESPHome runs on the machine itself. Python 3.13 and not the project's 3.14, although ESPHome's metadata allows it: ESPHome refused 3.14 because ESP32 builds broke (https://github.com/esphome/esphome/pull/11527), and no build on 3.14 has been tried here. The Python project stays on 3.14.

## Consequences

An ESPHome upgrade changes `firmware/pyproject.toml` and its lock only. A developer and CI get a second interpreter and environment, which uv installs by itself. The gateway pins its own `aioesphomeapi`, apart from the one inside ESPHome.

## Risks

- The `aioesphomeapi` of the gateway and the one in ESPHome drift apart. Limited by: the connection's record names both versions. Noticed by: the check on the board after flashing.
- An upgrade changes the pin and not the lock. Limited by: every command runs with `--locked`. Noticed by: the firmware check fails.

## Assumptions

- A1: ESPHome 2026.12.2 builds this board's firmware on Python 3.13. Check: run `esphome compile` once. If wrong: the Python pin of the firmware's project changes and nothing else does.

## Revisit when

An ESPHome release pins a PyYAML version that the root project accepts.
