"""Start Phoenix with its secrets, which Compose gives as files.

Phoenix reads them from environment variables only. This program puts them into
the environment of its own process, which `docker inspect` does not show, and
then becomes Phoenix.

It runs inside the Phoenix image, with Python 3.13 and the standard library.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SECRETS_FOLDER = Path("/run/secrets")

# The name of each secret, and of the variable Phoenix reads it from. The
# programs' key is Phoenix's admin secret, so Phoenix accepts it as it is.
VARIABLES = {
    "PHOENIX_SECRET": "PHOENIX_SECRET",
    "PHOENIX_API_KEY": "PHOENIX_ADMIN_SECRET",
    "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD": "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD",
}


def start(secrets_folder: Path) -> None:
    """Replace this process with Phoenix, or exit when a secret is empty."""
    env = dict(os.environ)
    for secret, variable in VARIABLES.items():
        value = (secrets_folder / secret).read_text(encoding="utf-8").strip()
        if not value:
            sys.exit(f"The secret {secret} is empty. Run './scripts/setup.sh volumes'.")
        env[variable] = value

    command = [sys.executable, "-m", "phoenix.server.main", "serve"]
    os.execve(sys.executable, command, env)  # noqa: S606 (fixed command, no shell)


if __name__ == "__main__":
    start(SECRETS_FOLDER)
