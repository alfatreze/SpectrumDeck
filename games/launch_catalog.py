#!/usr/bin/env python3
"""Launch the SpectrumDeck catalog with its local, user-triggered media runner."""

from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from download_media import game_by_rank, verify_entry


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
PAGE = HERE / "index.html"
CONFIG_PAGE = HERE / "config.html"
CATALOG = HERE / "metadata" / "top-100-readers.json"
DOWNLOADER = HERE / "download_media.py"
FORMAT_REFRESH = HERE / "refresh_archive_formats.py"
RIGHTS = {"commercial", "freeware", "shareware", "public-domain", "open-license"}
JOB_LOCK = threading.Lock()
ACTIVE_JOB_LOCK = threading.Lock()
ACTIVE_JOB = {"active": False, "startedAt": None}
PROGRESS_FILE = HERE / "local-media" / ".download-progress.json"


class CatalogServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_handler(token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "SpectrumDeckLocalCatalog/1.0"

        def log_message(self, fmt, *args):
            print("[catalog] " + fmt % args)

        def send_json(self, status: int, data: dict) -> None:
            body = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/progress":
                allowed_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
                if self.headers.get("Host", "") not in allowed_hosts:
                    self.send_error(403, "Local host header required")
                    return
                if not secrets.compare_digest(self.headers.get("X-SpectrumDeck-Token", ""), token):
                    self.send_error(403, "Invalid local session token")
                    return
                try:
                    progress = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    progress = {}
                with ACTIVE_JOB_LOCK:
                    active = dict(ACTIVE_JOB)
                self.send_json(200, {"active": active["active"], "startedAt": active["startedAt"], "progress": progress})
                return
            if self.path == "/api/catalog":
                catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
                manifest_path = HERE / "local-media" / "download-manifest.json"
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    manifest = {}
                wos_ranks = set()
                for game in catalog["games"]:
                    has_game_image = any(
                        any(term in str(item.get("format", "")).casefold()
                            for term in ("tape", "snapshot", "disk image"))
                        for item in game.get("assets", {}).get("availableFileFormats", [])
                    )
                    if has_game_image:
                        wos_ranks.add(int(game["rank"]))
                registered_ranks = {
                    int(entry["rank"])
                    for entry in manifest.get("downloads", [])
                    if isinstance(entry, dict)
                    and entry.get("sourceDiscovery") != "worldofspectrum-api"
                    and str(entry.get("rank", "")).isdigit()
                }
                by_rank = game_by_rank(catalog["games"])
                download_counts = {}
                completed_counts = {}
                for entry in manifest.get("downloads", []):
                    if not isinstance(entry, dict):
                        continue
                    _game, problem = verify_entry(entry, by_rank)
                    if problem:
                        continue
                    rank = str(int(entry["rank"]))
                    source = "wos" if entry.get("sourceDiscovery") == "worldofspectrum-api" else "registered"
                    category = entry["rightsCategory"]
                    download_counts.setdefault(rank, {}).setdefault(source, {})
                    download_counts[rank][source][category] = (
                        download_counts[rank][source].get(category, 0) + 1
                    )
                    game = by_rank.get(int(entry["rank"]))
                    if game:
                        destination = (
                            PROJECT / game["mediaPolicy"]["localPath"] / entry["kind"] / entry["filename"]
                        ).resolve()
                        local_media = (HERE / "local-media").resolve()
                        is_complete = local_media in destination.parents and destination.is_file() and destination.stat().st_size > 0
                        if is_complete:
                            completed_counts.setdefault(rank, {}).setdefault(source, {})
                            completed_counts[rank][source][category] = (
                                completed_counts[rank][source].get(category, 0) + 1
                            )
                self.send_json(200, {"games": [
                    {"rank": int(game["rank"]), "title": game["title"]}
                    for game in catalog["games"]
                ], "coverage": {
                    "total": len(catalog["games"]),
                    "wos": len(wos_ranks),
                    "registered": len(registered_ranks),
                }, "downloadCounts": download_counts, "completedCounts": completed_counts})
                return
            if self.path not in {"/", "/index.html", "/config.html"}:
                self.send_error(404)
                return
            page_path = CONFIG_PAGE if self.path == "/config.html" else PAGE
            page = page_path.read_text(encoding="utf-8")
            page = page.replace(
                "window.SPECTRUMDECK_RUNNER_TOKEN = null;",
                "window.SPECTRUMDECK_RUNNER_TOKEN = " + json.dumps(token) + ";",
            )
            body = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/api/run":
                self.send_error(404)
                return
            allowed_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if self.headers.get("Host", "") not in allowed_hosts:
                self.send_error(403, "Local host header required")
                return
            origin = self.headers.get("Origin")
            if origin and origin not in {
                f"http://127.0.0.1:{self.server.server_port}",
                f"http://localhost:{self.server.server_port}",
            }:
                self.send_error(403, "Same-origin request required")
                return
            if not secrets.compare_digest(self.headers.get("X-SpectrumDeck-Token", ""), token):
                self.send_error(403, "Invalid local session token")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 4096:
                    raise ValueError("request body is missing or too large")
                payload = json.loads(self.rfile.read(length))
                mode = payload.get("mode")
                rights = payload.get("rights")
                if mode not in {"prepare", "download", "download-tests", "formats", "add-source"}:
                    raise ValueError("mode must be prepare, download, download-tests, formats, or add-source")
                if (
                    not isinstance(rights, list)
                    or not set(rights) <= RIGHTS
                    or (mode != "formats" and not rights)
                ):
                    raise ValueError("select one or more supported rights categories")
                source = payload.get("source", "wos")
                if source not in {"wos", "registered"}:
                    raise ValueError("source must be wos or registered")
                limit = int(payload.get("limit", 100))
                if not 1 <= limit <= 100:
                    raise ValueError("title limit must be between 1 and 100")
                ranks = payload.get("ranks")
                if ranks is not None:
                    if mode != "download" or not isinstance(ranks, list) or not ranks:
                        raise ValueError("ranks are supported only as a non-empty list for selected downloads")
                    if any(type(rank) is not int or rank < 1 or rank > limit for rank in ranks):
                        raise ValueError("selected ranks must be integers within the configured title limit")
                    if len(set(ranks)) != len(ranks):
                        raise ValueError("selected ranks must not contain duplicates")
                if mode == "formats" and source != "wos":
                    raise ValueError("format refresh is available for the World of Spectrum API source")
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.send_json(400, {"error": str(exc)})
                return

            if mode == "formats":
                command = [sys.executable, str(FORMAT_REFRESH), "--limit", str(limit)]
            elif mode == "add-source":
                entry_fields = {
                    "rank", "kind", "rightsCategory", "rightsBasis", "license",
                    "sourcePage", "permissionUrl", "url", "filename", "sha256", "sourceDiscovery",
                }
                entry = payload.get("entry")
                if not isinstance(entry, dict) or set(entry) - entry_fields:
                    self.send_json(400, {"error": "source entry has missing or unsupported fields"})
                    return
                if entry.get("rightsCategory") not in RIGHTS:
                    self.send_json(400, {"error": "select a supported rights category for the source"})
                    return
                command = [
                    sys.executable, str(DOWNLOADER), "--add-entry-json",
                    json.dumps(entry, separators=(",", ":")),
                ]
            else:
                command = [
                    sys.executable, str(DOWNLOADER),
                    "--include-rights", ",".join(sorted(set(rights))),
                    "--limit", str(limit), "--source", source,
                ]
                if mode == "download":
                    command.append("--download")
                    command.extend(["--progress-file", str(PROGRESS_FILE)])
                    if ranks is not None:
                        command.extend(["--ranks", ",".join(map(str, ranks))])
                elif mode == "download-tests":
                    command.extend(["--download-tests", "--download"])
            if not JOB_LOCK.acquire(blocking=False):
                self.send_json(409, {"error": "Another local media job is already running."})
                return
            PROGRESS_FILE.unlink(missing_ok=True)
            with ACTIVE_JOB_LOCK:
                ACTIVE_JOB.update({"active": True, "startedAt": time.time()})
            try:
                result = subprocess.run(
                    command, cwd=PROJECT, capture_output=True, text=True, timeout=7200, check=False,
                )
                self.send_json(200 if result.returncode == 0 else 500, {
                    "exitCode": result.returncode,
                    "stdout": result.stdout[-12000:],
                    "stderr": result.stderr[-4000:],
                })
            except subprocess.TimeoutExpired:
                self.send_json(504, {"error": "The local media job exceeded 2 hours."})
            finally:
                with ACTIVE_JOB_LOCK:
                    ACTIVE_JOB.update({"active": False, "startedAt": None})
                JOB_LOCK.release()

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="localhost port (default: 8765)")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser automatically")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("--port must be between 1024 and 65535")

    token = secrets.token_urlsafe(32)
    server = CatalogServer(("127.0.0.1", args.port), make_handler(token))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"SpectrumDeck catalog running at {url}")
    print("This local runner only invokes the fixed authorized-media downloader. Press Ctrl-C to stop.")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local catalog.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
