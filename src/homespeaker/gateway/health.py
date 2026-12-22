"""The health check of the gateway's service (GATE-B18).

`python -m homespeaker.gateway.health` exits 0 only when a gateway on this
computer answers that its speech models are loaded. Whether the speaker can be
reached does not count.
"""

from __future__ import annotations

import asyncio
import sys

from homespeaker.gateway import control

LIMIT_SECONDS = 5.0


async def _ask() -> str:
    async with asyncio.timeout(LIMIT_SECONDS):
        return await control.request({"command": "health"})


def main() -> int:
    try:
        answer = asyncio.run(_ask())
    except (control.NoGatewayError, OSError, ValueError) as error:  # a timeout is an `OSError`
        print(f"Not healthy: {type(error).__name__}", file=sys.stderr)
        return 1
    if answer != "ready":
        print(f"Not healthy: {answer}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
