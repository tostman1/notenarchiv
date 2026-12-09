"""Pinned base-image security updates apply before both application stages."""

from pathlib import Path


def test_alpine_security_updates_are_shared_by_build_and_runtime():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    base = dockerfile.split("FROM python-base AS build", 1)[0]
    for package in (
        "krb5-libs=1.22.3-r0",
        "busybox=1.37.0-r32",
        "busybox-binsh=1.37.0-r32",
        "ssl_client=1.37.0-r32",
        "libcrypto3=3.5.10-r0",
        "libssl3=3.5.10-r0",
        "sqlite-libs=3.54.1-r0",
    ):
        assert package in base
    assert "FROM python-base\n" in dockerfile
