"""Use a private test CA and loopback for both gateway and fixture. No trust store edits."""

import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from clients.duckguard import call
import server
import server_lab


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def worker(args, n):
    proc = subprocess.Popen([sys.executable, "-B", *args], cwd=server.HERE)
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("TLS worker stopped")
            try:
                conn = http.client.HTTPSConnection("127.0.0.1", n, timeout=1)
                conn.request("GET", "/healthz")
                if conn.getresponse().status == 200:
                    break
            except OSError:
                time.sleep(0.04)
            finally:
                conn.close()
        else:
            raise TimeoutError("TLS readiness")
        yield
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


@unittest.skipUnless(
    shutil.which("openssl") and importlib.util.find_spec("uvicorn"),
    "requires OpenSSL and Uvicorn",
)
class SecureChannel(unittest.TestCase):
    def test_https_both_hops_and_untrusted_certificate(self):
        with tempfile.TemporaryDirectory() as home:
            work = Path(home)
            cert = work / "cert.pem"
            key = work / "key.pem"
            cfg = work / "lab.cnf"
            cfg.write_text(
                "[req]\ndistinguished_name=subject\nx509_extensions=ext\nprompt=no\n[subject]\nCN=localhost\n[ext]\nsubjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:TRUE\n"
            )
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-x509",
                    "-days",
                    "1",
                    "-config",
                    str(cfg),
                    "-keyout",
                    str(key),
                    "-out",
                    str(cert),
                ],
                check=True,
                stderr=subprocess.DEVNULL,
            )
            n = port()
            origin = f"https://127.0.0.1:{n}"
            profile = json.loads(server_lab.POLICY.read_bytes())
            profile["origin"] = origin
            policy = work / "config"
            policy.write_text(json.dumps(profile))
            state = work / "server"
            server.initialize(state, policy)
            server.private(work / "backend", secrets.token_hex(32))
            token = server.issue(state, "research")
            fixture = [
                "-c",
                "import sys,server,server_lab; from pathlib import Path; server.serve(server_lab.fixture(Path(sys.argv[1])),'127.0.0.1',int(sys.argv[2]),*sys.argv[3:])",
                home,
                str(n),
                str(cert),
                str(key),
            ]
            with patch.dict(os.environ, SSL_CERT_FILE=str(cert)), worker(fixture, n):
                m = port()
                args = [
                    "server.py",
                    "serve",
                    "--root",
                    str(state),
                    "--origin",
                    origin,
                    "--key-file",
                    str(work / "backend"),
                    "--port",
                    str(m),
                    "--cert",
                    str(cert),
                    "--cert-key",
                    str(key),
                ]
                with worker(args, m):
                    endpoint = f"https://127.0.0.1:{m}"
                    self.assertEqual(
                        call(endpoint, token, "forecast", {"station": "north"}),
                        (200, {"weather": "clear"}),
                    )
                    with patch.dict(os.environ, SSL_CERT_FILE=str(work / "no-ca")):
                        with self.assertRaises(ssl.SSLCertVerificationError):
                            call(endpoint, token, "forecast", {"station": "north"})
                with patch.dict(os.environ, SSL_CERT_FILE=str(work / "no-ca")):
                    with self.assertRaises(ssl.SSLCertVerificationError):
                        server.forward(
                            server.urlsplit(origin),
                            (work / "backend").read_text(),
                            profile["routes"]["forecast"],
                            {"station": "north"},
                        )
            self.assertEqual((work / "receipts").read_text().splitlines(), ["forecast"])
