# test_status_payload.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The payload `hub status` ends with, checked against its schema and its readers."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

import jsonschema
import pytest
from typer.testing import CliRunner

from sushicore.release_manifest import InstallAdditions, ReleaseVerifier

from sushihub.cli import app
from sushihub.services import licence_file, release_key, status_report
from sushihub.services.release_key import K_NO_KEY, verifier_for
from sushihub.services.hub_install import ALIAS_MARKER
from sushihub.services.identity import LicenceToken, SushiAccount
from sushihub.services.catalog import CATALOG
from sushihub.services.token_store import MemoryStore

from .support.fake_account_server import signed_in
from .support.release_files import (K_PUBLISHER_PUBLIC, binary_install, publisher_signer,
                                    publisher_verifier, seal_tree)
from .support.workspace_files import workspace_at

pytestmark = pytest.mark.medium

_SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "contract" / "status.schema.json")
                     .read_text(encoding="utf-8"))


def _git(cwd: Path, *args: str) -> None:
    """Run git in *cwd* with a fixed identity."""
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def _real_checkout(path: Path) -> None:
    """Make *path* a git repository with one commit on main."""
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    (path / "README.md").write_text("x", encoding="utf-8")
    _git(path, "add", "README.md")
    _git(path, "commit", "-q", "-m", "first")


def _never_called() -> SushiAccount:
    """Fail the test: the offline form must not build a Sushi Account client."""
    pytest.fail("the offline status built a Sushi Account client")


def _offline_rows(tmp_path) -> dict[str, dict]:
    """Return the offline status rows of the workspace under *tmp_path*, keyed by module name."""
    payload = status_report.build_status(home=tmp_path, client_factory=_never_called).payload
    return {row["name"]: row for row in payload["modules"]}


def _checked_row(report, name: str) -> dict:
    """Return the row of module *name* from a status *report*."""
    return {row["name"]: row for row in report.payload["modules"]}[name]


def test_the_offline_payload_matches_the_schema(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")
    _real_checkout(root / "sushiruntime")

    report = status_report.build_status(home=tmp_path, client_factory=_never_called)

    jsonschema.validate(report.payload, _SCHEMA)
    assert report.payload["checked_updates"] is False
    assert report.warnings == []


def test_the_module_list_carries_the_catalog_and_nothing_else(tmp_path, monkeypatch):
    """sushicore is a PyPI dependency of `hub`, so it is not one of the rows.

    It had a row until 2026-09-22, reporting `missing` on every machine that took
    sushicore from the index, which is every machine.
    """
    root = workspace_at(tmp_path / "ws", monkeypatch)
    _real_checkout(root / "sushiruntime")

    assert list(_offline_rows(tmp_path)) == list(CATALOG.names())


def test_a_checkout_row_carries_its_branch(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    _real_checkout(root / "sushiruntime")

    source = _offline_rows(tmp_path)["sushiruntime"]["source"]

    assert source["branch"] == "main"
    assert source["ahead"] is None


def test_a_checkout_row_carries_no_binary(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    _real_checkout(root / "sushiruntime")

    assert _offline_rows(tmp_path)["sushiruntime"]["binary"] is None


def test_a_module_that_is_absent_carries_no_source(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    _real_checkout(root / "sushiruntime")

    assert _offline_rows(tmp_path)["sushiai"]["source"] is None


def test_a_binary_row_carries_its_platform_and_licence_expiry(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")

    row = _offline_rows(tmp_path)["sushiengine"]

    assert row["binary"] == {"platform": "windows-x64", "licence_expires_at": None,
                             "verified": None}
    assert row["source"] is None
    assert row["latest_version"] is None


def test_the_hub_block_reports_the_alias_under_the_given_home(tmp_path, monkeypatch):
    workspace_at(tmp_path / "ws", monkeypatch)
    (tmp_path / ".bashrc").write_text(f"{ALIAS_MARKER}\nalias sh='hub'\n", encoding="utf-8")

    hub = status_report.build_status(home=tmp_path, client_factory=_never_called).payload["hub"]

    assert hub["alias"]["name"] == "sh"
    assert hub["latest_version"] is None


def test_checking_updates_fills_the_latest_release(tmp_path, monkeypatch, fake_id):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine", version="1.4.0")

    report = status_report.build_status(True, home=tmp_path,
                                        client_factory=lambda: signed_in(fake_id))

    jsonschema.validate(report.payload, _SCHEMA)
    assert report.payload["checked_updates"] is True
    assert _checked_row(report, "sushiengine")["latest_version"] == "1.4.2"
    assert report.warnings == []


def _refused_report(tmp_path, monkeypatch, fake_id):
    """Check updates for one binary install with a client that holds no session."""
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")
    return status_report.build_status(
        True, home=tmp_path, client_factory=lambda: SushiAccount(fake_id.url, MemoryStore()))


def test_a_refused_check_leaves_the_latest_release_null(tmp_path, monkeypatch, fake_id):
    report = _refused_report(tmp_path, monkeypatch, fake_id)

    assert _checked_row(report, "sushiengine")["latest_version"] is None


def test_a_refused_check_leaves_one_warning_naming_the_module(tmp_path, monkeypatch, fake_id):
    report = _refused_report(tmp_path, monkeypatch, fake_id)

    assert len(report.warnings) == 1
    assert report.warnings[0].startswith("sushiengine: ")


def _binary_row(tmp_path, monkeypatch, change) -> tuple[dict, list[str]]:
    """Return the sushiengine row and the warnings after *change* edits the placed install."""
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")
    change(root / "sushiengine")
    report = status_report.build_status(home=tmp_path, client_factory=_never_called, verify=True,
                                        verifier=publisher_verifier)
    return _checked_row(report, "sushiengine"), report.warnings


def test_a_changed_sealed_file_leaves_the_install_unverified_with_a_warning(tmp_path, monkeypatch):
    row, warnings = _binary_row(
        tmp_path, monkeypatch,
        lambda root: (root / "bin" / "se.txt").write_text("tampered", encoding="utf-8"))

    assert row["binary"]["verified"] is False
    assert len(warnings) == 1
    assert warnings[0].startswith("sushiengine: the install is refused")
    assert "bin/se.txt" in warnings[0]


def test_a_file_the_manifest_does_not_name_leaves_the_install_unverified(tmp_path, monkeypatch):
    row, _ = _binary_row(tmp_path, monkeypatch,
                         lambda root: (root / "extra.dll").write_bytes(b"x"))

    assert row["binary"]["verified"] is False


def test_the_licence_file_and_local_folder_a_manifest_names_leave_it_verified(
        tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    seal_tree(root / "sushiengine", publisher_signer(), product="sushiengine",
              additions=InstallAdditions(files=frozenset({"sushi-licence.jwt"}),
                                         folders=frozenset({"local"})))
    (root / "sushiengine" / "sushi-licence.jwt").write_text("token", encoding="utf-8")
    (root / "sushiengine" / "local").mkdir()
    (root / "sushiengine" / "local" / "state.db").write_bytes(b"state")

    report = status_report.build_status(home=tmp_path, client_factory=_never_called, verify=True,
                                        verifier=publisher_verifier)

    assert _checked_row(report, "sushiengine")["binary"]["verified"] is True
    assert report.warnings == []


def test_a_foreign_file_beside_the_licence_file_hub_wrote_leaves_the_install_unverified(
        tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    install = root / "sushiengine"
    seal_tree(install, publisher_signer(), product="sushiengine",
              additions=InstallAdditions(files=frozenset({"sushi-licence.jwt"}),
                                         folders=frozenset({"local"})))
    licence_file.store_licence(install, LicenceToken("token", "2027-01-26T00:00:00+00:00"))
    (install / "foreign.jwt").write_text("token", encoding="utf-8")

    report = status_report.build_status(home=tmp_path, client_factory=_never_called, verify=True,
                                        verifier=publisher_verifier)

    assert _checked_row(report, "sushiengine")["binary"]["verified"] is False
    (warning,) = report.warnings
    assert "in 1 file(s): foreign.jwt: not named" in warning


def test_a_build_with_no_release_key_gives_no_verdict_and_says_so(tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")

    report = status_report.build_status(home=tmp_path, client_factory=_never_called, verify=True,
                                        verifier=lambda: verifier_for(""))

    assert _checked_row(report, "sushiengine")["binary"]["verified"] is None
    assert report.warnings == [
        f"sushiengine: the install was not verified: {K_NO_KEY}"]


def test_without_verify_nothing_is_hashed_and_the_verdict_is_null_without_a_warning(
        tmp_path, monkeypatch):
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")
    (root / "sushiengine" / "bin" / "se.txt").write_text("tampered", encoding="utf-8")

    def never_built() -> ReleaseVerifier:
        pytest.fail("the plain status built a verifier")

    report = status_report.build_status(home=tmp_path, client_factory=_never_called,
                                        verifier=never_built)

    assert _checked_row(report, "sushiengine")["binary"]["verified"] is None
    assert report.warnings == []


def test_the_refused_modules_are_the_binary_rows_whose_verdict_is_false():
    payload = {"modules": [
        {"name": "a", "binary": {"verified": False}}, {"name": "b", "binary": {"verified": True}},
        {"name": "c", "binary": {"verified": None}}, {"name": "d", "binary": None}]}

    assert status_report.refused_modules(payload) == ["a"]


def _status_exit(tmp_path, monkeypatch, args, tamper):
    """Run `hub status` with the test publisher's key shipped; return its exit code."""
    root = workspace_at(tmp_path / "ws", monkeypatch)
    binary_install(root / "sushiengine")
    if tamper:
        (root / "sushiengine" / "bin" / "se.txt").write_text("tampered", encoding="utf-8")
    monkeypatch.setattr(release_key, "shipped_public_key",
                        lambda: base64.b64encode(K_PUBLISHER_PUBLIC).decode("ascii"))
    monkeypatch.setenv("HOME", str(tmp_path))
    return CliRunner().invoke(app, ["status", *args]).exit_code


def test_status_verify_exits_one_for_a_refused_install(tmp_path, monkeypatch):
    assert _status_exit(tmp_path, monkeypatch, ["--verify"], tamper=True) == 1


def test_status_verify_exits_zero_for_a_verified_install(tmp_path, monkeypatch):
    assert _status_exit(tmp_path, monkeypatch, ["--verify"], tamper=False) == 0


def test_plain_status_exits_zero_even_for_a_changed_install(tmp_path, monkeypatch):
    assert _status_exit(tmp_path, monkeypatch, [], tamper=True) == 0


def test_an_unknown_status_option_is_a_usage_error_apart_from_a_refusal(tmp_path, monkeypatch):
    assert _status_exit(tmp_path, monkeypatch, ["--no-such-option"], tamper=False) == 2
