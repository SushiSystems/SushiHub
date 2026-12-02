# release_key.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Builds the verifier of release signatures from the publisher's key this package ships.

The key lives in ``release_key.toml`` beside the catalog and nowhere else; its private half is a
secret of the release workflow. See cli/README.md, "Notes on the source".
"""

from __future__ import annotations

import base64
import binascii
from importlib.resources import files

from sushicore.release_manifest import Ed25519Verifier, ReleaseManifestError, ReleaseVerifier

from ..errors import HubError

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

#: The packaged file that holds the publisher's public key.
K_KEY_FILE = "release_key.toml"

#: The line a build with no key refuses every release with.
K_NO_KEY = "this Hub build carries no release key, so it installs no release"


class ReleaseKeyError(HubError):
    """Reports a build whose release key is missing or is not an Ed25519 public key."""


def shipped_public_key() -> str:
    """Return the base64 public key ``release_key.toml`` holds, empty when it holds none.

    Raises:
        ReleaseKeyError: The file does not parse as TOML.
    """
    text = files("sushihub").joinpath(K_KEY_FILE).read_text(encoding="utf-8")
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ReleaseKeyError(f"{K_KEY_FILE} is not TOML: {error}") from error
    key = document.get("public_key", "")
    if not isinstance(key, str):
        raise ReleaseKeyError(f"{K_KEY_FILE}: public_key is not text")
    return key


def verifier_for(public_key: str) -> ReleaseVerifier:
    """Return the verifier that accepts the signatures of *public_key* alone.

    Args:
        public_key: The 32 raw bytes of an Ed25519 public key in base64; empty for no key.

    Raises:
        ReleaseKeyError: *public_key* is empty, is not base64, or is not 32 bytes long.
    """
    if not public_key.strip():
        raise ReleaseKeyError(K_NO_KEY)
    try:
        raw = base64.b64decode(public_key.strip(), validate=True)
    except (binascii.Error, ValueError) as error:
        raise ReleaseKeyError(f"{K_KEY_FILE}: public_key is not base64") from error
    try:
        return Ed25519Verifier(raw)
    except ReleaseManifestError as error:
        raise ReleaseKeyError(f"{K_KEY_FILE}: {error}") from error


def publisher_verifier() -> ReleaseVerifier:
    """Return the verifier of the key this package ships; the machine adapter of the port.

    Raises:
        ReleaseKeyError: The shipped key is missing or malformed.
    """
    return verifier_for(shipped_public_key())
