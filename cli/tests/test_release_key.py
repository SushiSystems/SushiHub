# test_release_key.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The verifier `hub` builds from the publisher's key, and the build that carries none."""

from __future__ import annotations

import base64

import pytest
from sushicore.release_manifest import Ed25519Signer, generate_key_pair

from sushihub.services.release_key import ReleaseKeyError, shipped_public_key, verifier_for

pytestmark = pytest.mark.small

K_PAYLOAD = b"the bytes a release manifest signs"


def test_verifier_for_no_key_refuses_in_one_line():
    """A build with an empty key is refused with the line that says it carries none."""
    with pytest.raises(ReleaseKeyError) as refused:
        verifier_for("")
    assert str(refused.value) == ("this Hub build carries no release key, so it installs no "
                                  "release")


def test_verifier_for_a_key_accepts_that_keys_signature():
    """The verifier of a base64 public key accepts what its private half signed."""
    private, public = generate_key_pair()
    signature = Ed25519Signer(private).sign(K_PAYLOAD)
    verifier = verifier_for(base64.b64encode(public).decode("ascii"))
    assert verifier.is_signed_by_publisher(K_PAYLOAD, signature) is True


def test_verifier_for_a_key_refuses_another_keys_signature():
    """The verifier of one key refuses a signature made by a different private key."""
    _, public = generate_key_pair()
    foreign = Ed25519Signer(generate_key_pair()[0]).sign(K_PAYLOAD)
    verifier = verifier_for(base64.b64encode(public).decode("ascii"))
    assert verifier.is_signed_by_publisher(K_PAYLOAD, foreign) is False


@pytest.mark.parametrize("key, reason", [
    ("not base64!", "not base64"),
    (base64.b64encode(b"short").decode("ascii"), "32 bytes"),
], ids=["not base64", "wrong length"])
def test_verifier_for_a_malformed_key_names_the_fault(key, reason):
    """A key that is not base64, or is not 32 bytes long, is refused with the fault named."""
    with pytest.raises(ReleaseKeyError, match=reason):
        verifier_for(key)


def test_shipped_public_key_reads_the_packaged_file_as_text():
    """The packaged key file is found and parses, and the key it holds is text."""
    assert isinstance(shipped_public_key(), str)
