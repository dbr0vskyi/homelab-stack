"""Tests for the thermal exporter (overview.spec.md, SYS-B7).

The exporter is a script in its own container, not part of the package, so the
tests load it from its file.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Protocol, cast

import pytest
from prometheus_client import CollectorRegistry

from tests.conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "config/thermal-exporter/thermal_exporter.py"


class Exporter(Protocol):
    """The part of the exporter that the tests use."""

    registry: CollectorRegistry

    def collect_and_update_metrics(self) -> None: ...


@pytest.fixture
def exporter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Exporter:
    """An exporter with no vcgencmd, whose kernel files are in `tmp_path`."""
    spec = importlib.util.spec_from_file_location("thermal_exporter", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "CPU_FREQ_FILE", str(tmp_path / "freq"))
    monkeypatch.setattr(module, "THROTTLED_GLOB", str(tmp_path / "throttled*"))
    platform = {"model": "test", "vcgencmd_available": False, "thermal_zones": []}
    monkeypatch.setattr(
        module.RaspberryPiThermalExporter, "detect_platform", lambda _self: platform
    )
    return cast(Exporter, module.RaspberryPiThermalExporter())


# SYS-AC7
def test_a_missing_reading_is_not_exported(exporter: Exporter) -> None:
    exporter.collect_and_update_metrics()

    for name in (
        "rpi_cpu_temperature_celsius",
        "rpi_throttling_status",
        "rpi_core_voltage_volts",
        "rpi_arm_frequency_hz",
        "rpi_core_frequency_hz",
    ):
        assert exporter.registry.get_sample_value(name) is None, name


# SYS-AC7
def test_frequency_and_throttling_come_from_the_kernel(exporter: Exporter, tmp_path: Path) -> None:
    (tmp_path / "freq").write_text("2400000\n")
    (tmp_path / "throttled").write_text("c\n")  # bits 2 and 3: throttled, temperature limit

    exporter.collect_and_update_metrics()

    value = exporter.registry.get_sample_value
    assert value("rpi_arm_frequency_hz") == 2_400_000_000
    active = {
        reason: value("rpi_throttling_active", {"reason": reason})
        for reason in ("under_voltage", "arm_frequency_capped", "throttling", "soft_temp_limit")
    }
    assert active == {
        "under_voltage": 0,
        "arm_frequency_capped": 0,
        "throttling": 1,
        "soft_temp_limit": 1,
    }


# SYS-AC7
def test_a_lost_reading_disappears(exporter: Exporter, tmp_path: Path) -> None:
    (tmp_path / "freq").write_text("2400000\n")
    exporter.collect_and_update_metrics()
    (tmp_path / "freq").unlink()
    exporter.collect_and_update_metrics()

    assert exporter.registry.get_sample_value("rpi_arm_frequency_hz") is None
