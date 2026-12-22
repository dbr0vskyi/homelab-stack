"""Read an ESPHome configuration in tests, without running ESPHome.

ESPHome adds its own YAML tags, such as `!secret` and `!lambda`, which the safe
loader refuses. The loader here keeps each one as a `Tagged` value, so a test can
see that a value is a reference and not a literal (SPS-AC3).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Tagged:
    """A scalar with a tag: `!secret wifi_ssid` is `Tagged("!secret", "wifi_ssid")`."""

    tag: str
    value: str


class EsphomeLoader(yaml.SafeLoader):
    """The safe loader, extended with ESPHome's tags."""


def _keep_tag(loader: EsphomeLoader, node: yaml.ScalarNode) -> Tagged:
    return Tagged(node.tag, str(loader.construct_scalar(node)))


for _tag in ("!secret", "!lambda"):
    EsphomeLoader.add_constructor(_tag, _keep_tag)


def load_esphome_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        # S506 warns about unsafe loaders; this one is a subclass of SafeLoader.
        data: dict[str, Any] = yaml.load(handle, Loader=EsphomeLoader)  # noqa: S506
    return data
