# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Forbid service calls in every offline test, including provider SDK tests."""

import socket
from importlib import import_module
from importlib.util import find_spec

import httpx
import pytest


@pytest.fixture(autouse=True)
def forbid_live_http(monkeypatch):
    async def fail(*args, **kwargs):
        pytest.fail("A test attempted a live HTTP request.")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fail)
    if find_spec("httpx2") is not None:
        monkeypatch.setattr(import_module("httpx2").AsyncHTTPTransport, "handle_async_request", fail)

    # Windows asyncio creates its internal socket pair over loopback.
    loopback = {"127.0.0.1", "::1", "localhost"}
    original_dns = socket.getaddrinfo

    def checked_dns(host, *args, **kwargs):
        if host is None or host in loopback:
            return original_dns(host, *args, **kwargs)
        pytest.fail("A test attempted external DNS resolution.")

    monkeypatch.setattr(socket, "getaddrinfo", checked_dns)
    for method in ("connect", "connect_ex"):
        original = getattr(socket.socket, method)

        def checked_connect(sock, address, _original=original):
            if sock.family == getattr(socket, "AF_UNIX", None) or (
                isinstance(address, tuple) and address[0] in loopback
            ):
                return _original(sock, address)
            pytest.fail("A test attempted external socket access.")

        monkeypatch.setattr(socket.socket, method, checked_connect)
