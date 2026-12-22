"""The health check of the gateway's service, as voice-gateway.spec.md states it."""

from __future__ import annotations

import asyncio
import stat
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from homespeaker.gateway import control, health
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway

__all__ = ["fakes", "gateway_env"]  # fixtures


def check() -> int:
    """Run the check as Docker does, as a program of its own."""
    return subprocess.run(
        [sys.executable, "-m", "homespeaker.gateway.health"], check=False, timeout=30
    ).returncode


def test_healthy_with_loaded_models_and_no_device(fakes: Fakes) -> None:
    # GATE-AC18
    fakes.device.on = False

    async def run() -> None:
        async with running_gateway(fakes, connected=False):
            async with asyncio.timeout(20):
                while await asyncio.to_thread(health.main) != 0:
                    await asyncio.sleep(0.02)
            assert await asyncio.to_thread(check) == 0
            assert stat.S_IMODE(control.socket_path().stat().st_mode) == 0o600

    asyncio.run(run())


def test_not_healthy_while_the_models_load(fakes: Fakes) -> None:
    # GATE-AC18
    loaded = threading.Event()
    fakes.load_gate = lambda: loaded.wait(10)

    async def run() -> None:
        async with running_gateway(fakes, connected=False):
            try:
                assert await asyncio.to_thread(health.main) != 0
            finally:
                loaded.set()

    asyncio.run(run())


def test_not_healthy_when_nothing_listens(gateway_env: Path) -> None:
    # GATE-AC18
    assert health.main() != 0


def test_not_healthy_when_the_gateway_does_not_answer(
    gateway_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # GATE-AC18: a process that hangs still has its socket open.
    monkeypatch.setattr(health, "LIMIT_SECONDS", 0.2)

    async def run() -> None:
        release = asyncio.Event()

        async def hang(message: dict[str, object]) -> str:
            await release.wait()
            return "ready"

        server = await control.serve(hang)
        try:
            assert await asyncio.to_thread(health.main) != 0
        finally:
            release.set()
            await server.close()

    asyncio.run(run())
