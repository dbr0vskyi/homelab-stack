# The voice gateway, `homespeaker gateway`. Built from the repository root; what
# of it reaches the build is listed in .dockerignore.
#
# The speech engines come as wheels that carry their own native libraries, so
# no system package is installed.
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

# Use the image's Python, never a downloaded one.
ENV UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY src src
RUN uv sync --locked --no-dev --extra speech

# uid 1000 is the first user of Raspberry Pi OS, so `homespeaker say` on the host
# may open the gateway's socket. An empty volume takes the owner of /data.
RUN useradd --create-home --uid 1000 gateway \
    && mkdir -p /data /home/gateway/.local/share/homespeaker/run \
    && chown -R gateway:gateway /data /home/gateway

USER gateway
ENV PATH="/app/.venv/bin:$PATH"

CMD ["homespeaker", "gateway"]
