# release_files.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Provides the sealed release archives and the unpacked installs a test lays out on disk."""

from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path

from sushicore.release_manifest import (
    Ed25519Signer,
    Ed25519Verifier,
    InstallAdditions,
    ReleaseSigner,
    generate_key_pair,
    seal_release,
)

#: The key pair the publisher of every test release signs with.
K_PUBLISHER_PRIVATE, K_PUBLISHER_PUBLIC = generate_key_pair()

#: The fields every test release is sealed with unless a test names others.
K_FIELDS = {"product": "sushiengine", "version": "1.4.2", "platform": "windows-x64"}

#: The library versions every test release says it bundles.
K_BUNDLED = {"sushiruntime": "0.9.0"}

#: The one file a test release carries besides its manifest, and its text.
K_PAYLOAD = ("bin/se.txt", "the engine")


def publisher_signer() -> Ed25519Signer:
    """Return the signer of the test publisher."""
    return Ed25519Signer(K_PUBLISHER_PRIVATE)


def publisher_verifier() -> Ed25519Verifier:
    """Return the verifier that accepts the test publisher's signature alone."""
    return Ed25519Verifier(K_PUBLISHER_PUBLIC)


def foreign_signer() -> Ed25519Signer:
    """Return a signer whose key is not the test publisher's."""
    return Ed25519Signer(generate_key_pair()[0])


def zip_bytes(members: dict[str, str]) -> bytes:
    """Build a zip archive in memory out of a name-to-text map."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name, text in members.items():
            bundle.writestr(name, text)
    return buffer.getvalue()


def seal_tree(root: Path, signer: ReleaseSigner | None, additions: InstallAdditions | None = None,
              **fields: str) -> None:
    """Write the payload file under *root* and seal the tree with *signer*.

    Args:
        signer: Signs the manifest; None leaves it unsigned.
        additions: What the manifest says a placed install gains; none when None.
        fields: Overrides of :data:`K_FIELDS`.
    """
    named = {**K_FIELDS, **fields}
    payload = root / K_PAYLOAD[0]
    payload.parent.mkdir(parents=True, exist_ok=True)
    payload.write_text(K_PAYLOAD[1], encoding="utf-8", newline="")
    seal_release(root, named["product"], named["version"], named["platform"], K_BUNDLED, signer,
                 additions or InstallAdditions())


def release_members(signer: ReleaseSigner | None = None, **fields: str) -> dict[str, str]:
    """Return the members of a release archive sealed by *signer*, the publisher when None."""
    with tempfile.TemporaryDirectory() as where:
        root = Path(where)
        seal_tree(root, signer or publisher_signer(), **fields)
        return _members_of(root)


def unsigned_members(**fields: str) -> dict[str, str]:
    """Return the members of a release archive whose manifest carries no signature."""
    with tempfile.TemporaryDirectory() as where:
        root = Path(where)
        seal_tree(root, None, **fields)
        return _members_of(root)


def binary_install(path: Path, version: str = "1.4.2") -> None:
    """Lay out an unpacked binary install at *path*, sealed by the test publisher."""
    path.mkdir(parents=True, exist_ok=True)
    seal_tree(path, publisher_signer(), product=path.name, version=version)


def _members_of(root: Path) -> dict[str, str]:
    """Return every file under *root* as an archive member name and its text."""
    return {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted(root.rglob("*")) if path.is_file()}

