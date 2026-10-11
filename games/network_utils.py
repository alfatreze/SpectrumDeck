"""TLS defaults for SpectrumDeck's metadata and explicitly authorized downloads."""

from __future__ import annotations

import fcntl
import json
import os
import ssl
import time
from pathlib import Path


REQUEST_STATE = Path(__file__).resolve().parent / "local-media" / ".request-state.json"
REQUEST_LOCK = REQUEST_STATE.with_suffix(".lock")


def wait_for_request(min_interval_seconds: int = 15) -> None:
    """Serialize outbound archive/API requests and enforce a persistent delay."""
    REQUEST_STATE.parent.mkdir(parents=True, exist_ok=True)
    REQUEST_LOCK.touch(exist_ok=True)
    while True:
        with REQUEST_LOCK.open("r+") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                try:
                    state = json.loads(REQUEST_STATE.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    state = {}
                last = float(state.get("lastRequestAt", 0))
                delay = min_interval_seconds - (time.time() - last)
                if delay <= 0:
                    REQUEST_STATE.write_text(
                        json.dumps({"lastRequestAt": time.time()}), encoding="utf-8"
                    )
                    return
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        time.sleep(delay)


class AccessRefusedError(RuntimeError):
    """The remote source denied or rate-limited access; stop the whole job."""


def trusted_ssl_context() -> ssl.SSLContext:
    """Use a normal verified TLS context with an available system CA bundle."""
    candidates: list[Path] = []
    configured = os.environ.get("SSL_CERT_FILE")
    if configured:
        candidates.append(Path(configured))
    try:
        import certifi
        candidates.append(Path(certifi.where()))
    except ImportError:
        pass
    candidates.extend((
        Path("/etc/ssl/cert.pem"),
        Path("/etc/ssl/certs/ca-certificates.crt"),
    ))
    for candidate in candidates:
        if candidate.is_file():
            return ssl.create_default_context(cafile=str(candidate))
    return ssl.create_default_context()
