"""Synchronous Python client. No proxy environment, redirects or automatic retries."""

import http.client
import json
import re
from urllib.parse import urlsplit


def call(origin, token, action, arguments, *, demo=False):
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]{0,63}", action) or not isinstance(
        arguments, dict
    ):
        raise ValueError("Invalid action or arguments")
    u = urlsplit(origin)
    if (
        not re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]{1,5})?", origin)
        and not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", origin)
        and not (demo and origin == "http://gateway:8844")
    ):
        raise ValueError("Use a trusted HTTPS origin")
    conn = (
        http.client.HTTPSConnection
        if u.scheme == "https"
        else http.client.HTTPConnection
    )(u.hostname, u.port, timeout=55)
    try:
        conn.request(
            "POST",
            "/v1/actions/" + action,
            json.dumps(arguments, allow_nan=False).encode(),
            {"Content-Type": "application/json", "Authorization": "Bearer " + token},
        )
        res = conn.getresponse()
        raw = res.read(16385)
        if len(raw) > 16384 or res.getheader("Content-Type") != "application/json":
            raise ValueError("Invalid response")
        return res.status, json.loads(raw)
    finally:
        conn.close()
