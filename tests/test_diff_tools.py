from __future__ import annotations

import json
from pathlib import Path

import pytest

from oasbench.adapters import diff_tools

SPEC = "openapi: {version}\ninfo: {{title: t, version: '1'}}\npaths: {{}}\n"


def write(tmp_path: Path, name: str, version: str) -> str:
    path = tmp_path / name
    path.write_text(SPEC.format(version=version), encoding="utf-8")
    return str(path)


def recorded_command(monkeypatch: pytest.MonkeyPatch, old: str, new: str) -> list[str]:
    calls: list[list[str]] = []

    def fake_run(command: list[str]) -> str:
        calls.append(command)
        return "[]"

    monkeypatch.setattr(diff_tools, "_run", fake_run)
    assert diff_tools.oasdiff("oasdiff", old, new) == {"breaking": False}
    assert len(calls) == 1
    return calls[0]


@pytest.mark.parametrize(("old", "new"), [("3.0.4", "3.1.1"), ("3.1.1", "3.0.3"), ("3.1.0", "3.2.0")])
def test_cross_version_pairs_pass_auto_upgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, old: str, new: str
) -> None:
    command = recorded_command(
        monkeypatch, write(tmp_path, "old.yaml", old), write(tmp_path, "new.yaml", new)
    )
    assert command[-1] == "--auto-upgrade"


@pytest.mark.parametrize(("old", "new"), [("3.1.1", "3.1.1"), ("3.0.3", "3.0.4"), ("3.1.0", "3.1.1")])
def test_same_version_pairs_use_default_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, old: str, new: str
) -> None:
    old_path, new_path = write(tmp_path, "old.yaml", old), write(tmp_path, "new.yaml", new)
    command = recorded_command(monkeypatch, old_path, new_path)
    assert command == ["oasdiff", "breaking", old_path, new_path, "--format", "json"]


def test_minor_version_reads_the_openapi_field(tmp_path: Path) -> None:
    assert diff_tools.oas_minor_version(write(tmp_path, "a.yaml", "3.0.4")) == (3, 0)
    assert diff_tools.oas_minor_version(write(tmp_path, "b.yaml", "3.1.1")) == (3, 1)
    swagger = tmp_path / "c.yaml"
    swagger.write_text("swagger: '2.0'\n", encoding="utf-8")
    assert diff_tools.oas_minor_version(str(swagger)) is None


def test_oasdiff_runs_only_breaking_unless_change_ids_are_asked_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def fake_run(command: list[str]) -> str:
        calls.append(command)
        return '[{"id": "a", "level": 3}]'

    monkeypatch.setattr(diff_tools, "_run", fake_run)
    path = write(tmp_path, "a.yaml", "3.1.1")

    assert diff_tools.oasdiff("oasdiff", path, path) == {"breaking": True}
    assert [command[1] for command in calls] == ["breaking"]


def test_oasdiff_returns_every_change_id_from_the_changelog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outputs = {
        "breaking": '[{"id": "a", "level": 3}]',
        "changelog": json.dumps(
            [{"id": "b", "level": 1}, {"id": "a", "level": 3}, {"id": "b"}, {"level": 2}]
        ),
    }
    calls: list[list[str]] = []

    def fake_run(command: list[str]) -> str:
        calls.append(command)
        return outputs[command[1]]

    monkeypatch.setattr(diff_tools, "_run", fake_run)
    path = write(tmp_path, "a.yaml", "3.1.1")

    assert diff_tools.oasdiff("oasdiff", path, path, with_changes=True) == {
        "breaking": True,
        "changes": ["a", "b"],
    }
    assert calls[1] == ["oasdiff", "changelog", path, path, "--format", "json", "--level", "INFO"]


def test_oasdiff_warnings_are_not_breaking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(diff_tools, "_run", lambda command: '[{"id": "w", "level": 2}]')
    path = write(tmp_path, "a.yaml", "3.1.1")

    assert diff_tools.oasdiff("oasdiff", path, path) == {"breaking": False}
