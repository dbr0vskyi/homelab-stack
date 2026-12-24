"""The suites of a folder: the case files that name one (evaluation.spec.md, EVAL-B37)."""

from pathlib import Path

import yaml

from homespeaker.evaluation.cases import CaseFile, CaseFileError, load_case_file


class SuiteError(ValueError):
    """A file of the folder cannot be read or cannot be a suite; the message names it."""


def _names_a_suite(path: Path) -> bool:
    """Whether the file's YAML is a mapping with the key `suite`."""
    try:
        data: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as error:  # PyYAML lets plain Python errors out as well as its own
        # Its suite cannot be known, so the file cannot be left out in silence.
        msg = f"{path}: the file cannot be read as YAML: {' '.join(str(error).split())}"
        raise SuiteError(msg) from error
    return isinstance(data, dict) and "suite" in data


def find_suites(folder: Path) -> dict[str, CaseFile]:
    """The suites of the `*.yaml` files directly in `folder`, by name, in name order."""
    return {name: case_file for name, (_, case_file) in find_suite_files(folder).items()}


def find_suite_files(folder: Path) -> dict[str, tuple[Path, CaseFile]]:
    """The same suites, each with the path of its file."""
    found: dict[str, tuple[Path, CaseFile]] = {}
    for path in sorted(folder.glob("*.yaml")):
        if not _names_a_suite(path):
            continue
        try:
            case_file = load_case_file(path)
        except (OSError, CaseFileError) as error:
            msg = f"{path}: {error}"
            raise SuiteError(msg) from error
        name = case_file.suite
        # The name becomes a file name (the score of the suite), so it must be a plain one.
        if not name or name.startswith(".") or name != Path(name).name:
            msg = f"{path}: {name!r} cannot be the name of a suite"
            raise SuiteError(msg)
        if name in found:
            msg = f"{found[name][0]} and {path}: both name the suite {name!r}"
            raise SuiteError(msg)
        found[name] = (path, case_file)
    return {name: found[name] for name in sorted(found)}
