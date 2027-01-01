"""Delivery of simulated messages to an explicitly chosen ARMOR-SERVER.

Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>. GPL-3.0-or-later.
"""

from __future__ import annotations

import hashlib
import hmac
import http.client
import ipaddress
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROUTES = {"telemetry": "/api/v1/telemetry", "health": "/api/v1/health", "solar": "/api/v1/solar", "electrical": "/api/v1/electrical/readings", "alarm": "/api/v1/alarm/state", "network": "/api/v1/network/state"}


def kind_of(topic: str) -> str | None:
    """The ingest route of a message by its topic, or None when the server takes it only from the broker (the `info` of a node)."""
    for prefix, kind in (("armor/solar/", "solar"), ("armor/electrical/", "electrical"), ("armor/alarm/", "alarm"), ("armor/network/", "network")):
        if topic.startswith(prefix):
            return kind
    leaf = topic.rsplit("/", 1)[1]
    return leaf if leaf in ("telemetry", "health") else None


class NoRedirects(HTTPRedirectHandler):
    """A token or a session travels in the request: an answer that sends it somewhere else is refused instead of followed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001 - the signature of the standard library
        return None


urlopen = build_opener(NoRedirects()).open


def is_loopback(host: str) -> bool:
    """Whether a host name or address is this machine: the only one a simulation reaches without being told to."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class DeliveryError(RuntimeError):
    """The server refused or could not be reached."""


def explain_refusal(code: int) -> str:
    """What a 4xx answer means for the person running the simulator: it is the settings that are wrong, not the network."""
    if code in (401, 403):
        return "the ingest token is wrong or missing (check --ingest-token against ARMOR_INGEST_TOKEN of the server; with ARMOR_INGEST_STRICT=1 on the server add --per-node-token)"
    if code == 404:
        return "the server has no such route (check that --server-url is the ARMOR-SERVER of this version)"
    if code in (400, 422):
        return "the server found the message invalid (the simulator and the server disagree on the contract)"
    if code == 413:
        return "the message is larger than the server accepts"
    if code == 429:
        return "the server is rate limiting this sender: slow the simulation down"
    return "a settings problem, not a network one: retrying cannot help"


def check_server_url(server_url: str) -> str:
    """Only a plain http(s) origin is accepted: no credentials, path or query in the URL."""
    parsed = urlparse(server_url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password is not None or "@" in parsed.netloc
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.params):
        raise ValueError("--server-url must be a plain http(s) origin such as http://127.0.0.1:18080")
    return f"{parsed.scheme}://{parsed.netloc}"


def node_token(ingest_token: str, node_id: str) -> str:
    """The token of one node, derived from the ingest token as ARMOR-SERVER does (HMAC-SHA256 of "armor-node:<id>"): the only one accepted when the server is strict."""
    return hmac.new(ingest_token.encode(), f"armor-node:{node_id}".encode(), hashlib.sha256).hexdigest()


def post(server_url: str, token: str, kind: str, payload: dict, timeout: float = 5.0, attempts: int = 3, pause_s: float = 0.5, per_node: bool = False) -> int:
    """POST one message with the ingest token (or, with `per_node`, the token derived for the node of the message). Returns the HTTP status.

    A 4xx answer is final (the message or token is wrong, retrying cannot help).
    A network error or 5xx is retried a few times with a short pause.
    """
    if kind not in ROUTES:
        raise ValueError(f"unknown message kind {kind!r}")
    request = Request(
        f"{server_url.rstrip('/')}{ROUTES[kind]}", data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {node_token(token, str(payload.get('node_id', ''))) if per_node else token}"},
    )
    last = "no attempt was made"
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=timeout) as response:  # noqa: S310 - the scheme is checked by check_server_url
                if response.status != 202:
                    raise DeliveryError(f"server returned {response.status}")
                return response.status
        except HTTPError as error:
            error.close()
            if error.code < 500:
                raise DeliveryError(f"server rejected the {kind}: HTTP {error.code}: {explain_refusal(error.code)}") from error
            last = f"HTTP {error.code}"
        except URLError:
            last = "server is unreachable"
        except (OSError, http.client.HTTPException):   # a read that timed out, a connection reset halfway, a cut or garbled answer: the same as an unreachable server (it used to end the run with a traceback)
            last = "the server did not answer in time"
        if attempt + 1 < attempts:
            time.sleep(pause_s)
    raise DeliveryError(f"{last} after {attempts} attempts")
