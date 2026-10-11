#!/usr/bin/env python3
"""Prepare local Spectrum media folders and fetch explicitly authorized assets.

Any source host is accepted for exact HTTPS direct-file URLs. This tool does not
crawl archive pages or infer permission from a download link. ZIP files are saved
intact, not extracted. Only manifest entries with a supported license or
rights-holder permission record are eligible.
"""

from __future__ import annotations

import argparse
import calendar
import csv
from datetime import date
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from network_utils import AccessRefusedError, trusted_ssl_context, wait_for_request


HERE = Path(__file__).resolve().parent
CATALOG = HERE / "metadata" / "top-100-readers.json"
MEDIA_ROOT = HERE / "local-media"
MANIFEST = MEDIA_ROOT / "download-manifest.json"
REPORT = HERE / "local-media" / "DOWNLOAD_REPORT.csv"
DEFAULT_PROGRESS_FILE = MEDIA_ROOT / ".download-progress.json"
MAX_BYTES = 640 * 1024 * 1024
ROLLING_FILES = 500
ROLLING_BYTES = 2500 * 1024 * 1024
ROLLING_WINDOW = 24 * 60 * 60
DOWNLOAD_STATE = MEDIA_ROOT / ".download-state.json"

OPEN_LICENSES = {
    "0BSD", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0",
    "CC-BY-3.0", "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0",
    "GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only",
    "GPL-3.0-or-later", "MIT", "Unlicense", "public-domain",
}
KINDS = {"game", "cover", "screenshots", "manual", "picture", "audio", "archive"}
RIGHTS_CATEGORIES = {"commercial", "freeware", "shareware", "public-domain", "open-license"}
EXTENSIONS = {
    ".tap", ".tzx", ".pzx", ".sna", ".z80", ".szx", ".dsk", ".trd",
    ".udi", ".img", ".mgt", ".scl", ".mdr", ".scr", ".rzx", ".ay", ".mp3",
    ".txt", ".zip", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf",
}
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
LOCAL_EVIDENCE = re.compile(r"^local:([A-Za-z0-9][A-Za-z0-9._/-]{0,179})(?:#([A-Za-z0-9._-]{1,80}))?$")
WOS_APPROVAL = MEDIA_ROOT / "rights" / "world-of-spectrum-bulk-access-approval.md"


def load_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def ensure_manifest() -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    if MANIFEST.exists():
        return
    template = {
        "instructions": (
            "Add exact HTTPS file URLs from sources you can lawfully access. Commercial local-use downloads may use the approved rights-holder permission record; public redistribution is not included. "
            "rightsCategory is a filter label (commercial/freeware/shareware/public-domain/open-license), not permission. "
            "The selected category must also pass rightsBasis and permissionUrl checks. permissionUrl may be HTTPS evidence or local:path#reference under games/local-media/. Archive availability alone is not permission."
        ),
        "exampleEntry": {
            "rank": 5,
            "kind": "game",
            "rightsCategory": "commercial",
            "rightsBasis": "rights-holder-permission",
            "license": "",
            "sourcePage": "https://example.org/game-page",
            "permissionUrl": "local:rights/rights-permission.md#GRANT-2026-AGW-001",
            "url": "https://example.org/authorized-game-file.tzx",
            "filename": "game-file.tzx",
            "sha256": "",
        },
        "downloads": [],
    }
    MANIFEST.write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")


def game_by_rank(games: list[dict]) -> dict[int, dict]:
    return {int(game["rank"]): game for game in games}


def wos_approval_problem() -> str | None:
    """Check the locally recorded physical approval, fixed catalog, and term."""
    try:
        record = WOS_APPROVAL.read_text(encoding="utf-8")
    except OSError:
        return "World of Spectrum physical approval record is missing"
    if "**Decision:** Approved by physical letter" not in record:
        return "World of Spectrum approval is not recorded as approved"
    approved_hash = re.search(r"SHA-256 `?([a-fA-F0-9]{64})", record)
    if not approved_hash:
        return "initial approved catalog snapshot hash is missing from the World of Spectrum approval record"
    letter_date = re.search(r"Letter date:\s*(\d{4}-\d{2}-\d{2})", record)
    received_date = re.search(r"Received:\s*(\d{4}-\d{2}-\d{2})", record)
    if not letter_date or not received_date:
        return "record the physical letter date and receipt date before downloading"
    try:
        start = date.fromisoformat(letter_date.group(1))
        received = date.fromisoformat(received_date.group(1))
    except ValueError:
        return "physical letter and receipt dates must use YYYY-MM-DD"
    if start > received or received > date.today():
        return "receipt date must be on or after the letter date and not in the future"
    end_month = start.month % 12 + 1
    end_year = start.year + (1 if start.month == 12 else 0)
    end_day = min(start.day, calendar.monthrange(end_year, end_month)[1])
    expiry = date(end_year, end_month, end_day)
    if date.today() > expiry:
        return f"World of Spectrum approval expired on {expiry.isoformat()}"
    return None


def verify_entry(entry: dict, games: dict[int, dict]) -> tuple[dict, str | None]:
    try:
        rank = int(entry["rank"])
        game = games[rank]
    except (KeyError, TypeError, ValueError):
        return {}, "unknown or missing catalog rank"

    basis = entry.get("rightsBasis")
    category = entry.get("rightsCategory")
    if category not in RIGHTS_CATEGORIES:
        return game, "rightsCategory must be commercial, freeware, shareware, public-domain, or open-license"
    license_id = entry.get("license")
    permission_url = entry.get("permissionUrl", "")
    if not isinstance(permission_url, str):
        return game, "permissionUrl must be a valid evidence reference"
    if entry.get("sourceDiscovery") == "worldofspectrum-api":
        if entry.get("archiveTitleVerified") is not True or entry.get("archiveRecordTitle") != game.get("title"):
            return game, "archive file title has not been verified against this catalog title; refresh archive links before downloading"
    if basis == "open-license":
        if license_id not in OPEN_LICENSES:
            return game, "license is missing or not in the supported open-license list"
        permission_link = urlparse(permission_url)
        if permission_link.scheme != "https" or not permission_link.netloc:
            return game, "open-license permissionUrl must be an HTTPS link to the license terms"
    elif basis != "rights-holder-permission":
        return game, "rightsBasis must be open-license or rights-holder-permission"
    else:
        permission_link = urlparse(permission_url)
        is_https_evidence = permission_link.scheme == "https" and bool(permission_link.netloc)
        local_match = LOCAL_EVIDENCE.fullmatch(permission_url)
        is_local_evidence = False
        if local_match:
            local_path = (MEDIA_ROOT / local_match.group(1)).resolve()
            is_local_evidence = MEDIA_ROOT.resolve() in local_path.parents and local_path.is_file()
        if not (is_https_evidence or is_local_evidence):
            return game, "permissionUrl must be HTTPS evidence or an existing local: file reference under games/local-media/"

    url = entry.get("url", "")
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return game, "download URL must be an exact HTTPS file URL"
    if entry.get("kind") not in KINDS:
        return game, "kind must be game, cover, screenshots, manual, picture, audio, or archive"
    source_page = urlparse(entry.get("sourcePage", ""))
    if source_page.scheme != "https" or not source_page.netloc:
        return game, "sourcePage must link to the page where the file was found"
    wos_domains = ("worldofspectrum.org", "worldofspectrum.net")
    hosts = {parsed.hostname or "", source_page.hostname or ""}
    if any(host == domain or host.endswith("." + domain) for host in hosts for domain in wos_domains):
        if problem := wos_approval_problem():
            return game, "World of Spectrum media retrieval is blocked: " + problem
    filename = entry.get("filename", "")
    if not SAFE_FILENAME.fullmatch(filename) or Path(filename).suffix.lower() not in EXTENSIONS:
        return game, "filename must be safe and use a supported media extension"
    expected_hash = entry.get("sha256")
    if expected_hash and not re.fullmatch(r"[a-fA-F0-9]{64}", expected_hash):
        return game, "sha256 must contain exactly 64 hexadecimal characters"
    return game, None


def verify_test_entry(entry: dict) -> tuple[dict, str | None]:
    """Validate a freely licensed test title without assigning it a poll rank."""
    if not isinstance(entry.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", entry["id"]):
        return {}, "test title id must be a lowercase slug"
    if not isinstance(entry.get("title"), str) or not entry["title"].strip():
        return {}, "test title needs a display title"
    game, problem = verify_entry({**entry, "rank": 0}, {0: {"rank": 0, "title": entry["title"]}})
    if problem:
        return game, problem
    relative = entry.get("localPath", "")
    if not isinstance(relative, str) or not relative.startswith("games/local-media/open-license-tests/"):
        return game, "test-title destination must stay under games/local-media/open-license-tests/"
    destination = (HERE.parent / relative).resolve()
    if MEDIA_ROOT.resolve() not in destination.parents:
        return game, "test-title destination escapes games/local-media/"
    return game, None


def write_progress(path: Path | None, progress: dict) -> None:
    if path is None:
        return
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(progress, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def add_manifest_entry(entry: dict, games: dict[int, dict]) -> tuple[bool, str]:
    game, problem = verify_entry(entry, games)
    if problem:
        return False, problem
    manifest = load_json(MANIFEST)
    downloads = manifest.setdefault("downloads", [])
    if any(
        str(old.get("rank", "")) == str(entry["rank"])
        and old.get("kind") == entry.get("kind")
        and old.get("url") == entry.get("url")
        for old in downloads if isinstance(old, dict)
    ):
        return False, "this title, media type, and download URL are already in the manifest"
    downloads.append(entry)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return True, f"Added {entry['kind']} source for #{game['rank']} {game['title']} to the local manifest."


class DailyLimitReached(RuntimeError):
    pass


def rolling_downloads() -> list[dict[str, float | int]]:
    try:
        items = json.loads(DOWNLOAD_STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        items = []
    cutoff = time.time() - ROLLING_WINDOW
    current = [item for item in items if float(item.get("time", 0)) > cutoff]
    if len(current) != len(items):
        DOWNLOAD_STATE.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    return current


def retry_after_seconds(value: str | None) -> float:
    if not value:
        return 0
    try:
        return max(0, float(value))
    except ValueError:
        try:
            return max(0, (parsedate_to_datetime(value).timestamp() - time.time()))
        except (TypeError, ValueError, OverflowError):
            return 0


def download(entry: dict, destination: Path, replace_existing: bool = False, progress_callback=None) -> tuple[str, str]:
    if destination.is_file() and destination.stat().st_size > 0 and not replace_existing:
        return "skipped-existing", "file already exists; remove it or use --force"

    request = urllib.request.Request(
        entry["url"], headers={"User-Agent": "SpectrumDeckLocalArchive/1.0 (private local research)"}
    )
    temporary = destination.with_name(destination.name + ".part")
    digest = hashlib.sha256()
    total = 0
    recent = rolling_downloads()
    prior_bytes = sum(int(item.get("bytes", 0)) for item in recent)
    if len(recent) >= ROLLING_FILES or prior_bytes >= ROLLING_BYTES:
        raise DailyLimitReached("rolling 24-hour download limit reached; stopping the run")

    try:
        for attempt in range(2):
            if progress_callback:
                progress_callback({"phase": "waiting", "bytesTransferred": total, "contentLength": 0})
            wait_for_request(15)
            try:
                with urllib.request.urlopen(request, timeout=30, context=trusted_ssl_context()) as response, temporary.open("wb") as out:
                    if urlparse(response.geturl()).scheme != "https":
                        raise ValueError("server redirected away from HTTPS")
                    try:
                        content_length = int(response.headers.get("Content-Length", "0"))
                    except ValueError:
                        content_length = 0
                    if progress_callback:
                        progress_callback({"phase": "transferring", "bytesTransferred": total, "contentLength": content_length})
                    last_progress = time.monotonic()
                    while True:
                        block = response.read(64 * 1024)
                        if not block:
                            break
                        total += len(block)
                        if total > MAX_BYTES:
                            raise ValueError(f"download exceeds {MAX_BYTES} byte safety limit")
                        if prior_bytes + total > ROLLING_BYTES:
                            raise DailyLimitReached("rolling 24-hour transfer-volume limit reached; stopping the run")
                        digest.update(block)
                        out.write(block)
                        if progress_callback and (time.monotonic() - last_progress >= 1 or total % (1024 * 1024) < len(block)):
                            progress_callback({"phase": "transferring", "bytesTransferred": total, "contentLength": content_length})
                            last_progress = time.monotonic()
                expected = entry.get("sha256")
                if expected and digest.hexdigest().lower() != expected.lower():
                    raise ValueError("SHA-256 does not match manifest")
                os.replace(temporary, destination)
                recent.append({"time": time.time(), "bytes": total})
                DOWNLOAD_STATE.write_text(json.dumps(recent, indent=2) + "\n", encoding="utf-8")
                if progress_callback:
                    progress_callback({"phase": "file-complete", "bytesTransferred": total, "contentLength": total})
                return "downloaded", digest.hexdigest()
            except urllib.error.HTTPError as exc:
                if 400 <= exc.code < 500:
                    raise AccessRefusedError(f"HTTP {exc.code}; stopping the entire run without retry") from exc
                if attempt == 0 and 500 <= exc.code <= 599:
                    delay = max(60, retry_after_seconds(exc.headers.get("Retry-After")))
                    if progress_callback:
                        progress_callback({"phase": "retrying", "bytesTransferred": total, "contentLength": 0, "waitSeconds": int(delay), "message": f"Source returned HTTP {exc.code}; retrying after the server delay."})
                    temporary.unlink(missing_ok=True)
                    time.sleep(delay)
                    total = 0
                    digest = hashlib.sha256()
                    continue
                raise
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 0:
                    if progress_callback:
                        progress_callback({"phase": "retrying", "bytesTransferred": total, "contentLength": 0, "waitSeconds": 60, "message": "The source connection timed out or failed; retrying in 60 seconds."})
                    temporary.unlink(missing_ok=True)
                    time.sleep(60)
                    total = 0
                    digest = hashlib.sha256()
                    continue
                raise exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        temporary.unlink(missing_ok=True)
        return "error", str(exc)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true",
        help="download eligible manifest entries (default only prepares folders and report)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="replace files already present (downloads still require an eligible manifest entry)",
    )
    parser.add_argument(
        "--include-rights", default="open-license,public-domain",
        help="comma-separated rights categories to include; defaults to open-license,public-domain",
    )
    parser.add_argument(
        "--limit", type=int, default=100,
        help="process authorized files only for the first N ranked titles (1-100)",
    )
    parser.add_argument(
        "--source", choices=("wos", "registered", "all"), default="all",
        help="include World of Spectrum API files, manually registered files, or both",
    )
    parser.add_argument(
        "--ranks", default="",
        help="optional comma-separated catalog ranks to process (1-100)",
    )
    parser.add_argument("--progress-file", default="", help=argparse.SUPPRESS)
    parser.add_argument(
        "--add-entry-json",
        help="validate and add one rights-documented manifest entry (JSON object)",
    )
    parser.add_argument(
        "--download-tests", action="store_true",
        help="download only separately listed open-license test titles",
    )
    args = parser.parse_args()
    include_rights = {value.strip() for value in args.include_rights.split(",") if value.strip()}
    if not include_rights or not include_rights <= RIGHTS_CATEGORIES:
        parser.error("--include-rights must contain one or more of: " + ", ".join(sorted(RIGHTS_CATEGORIES)))
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    selected_ranks = None
    if args.ranks:
        try:
            rank_values = [int(value.strip()) for value in args.ranks.split(",")]
        except ValueError:
            parser.error("--ranks must be comma-separated integers from 1 to 100")
        if not rank_values or len(set(rank_values)) != len(rank_values) or any(
            rank < 1 or rank > 100 or rank > args.limit for rank in rank_values
        ):
            parser.error("--ranks must contain unique ranks from 1 through the configured title limit")
        selected_ranks = set(rank_values)
    progress_path = Path(args.progress_file).resolve() if args.progress_file else None
    if progress_path and MEDIA_ROOT.resolve() not in progress_path.parents:
        parser.error("--progress-file must stay under games/local-media/")

    catalog = load_json(CATALOG)
    games = catalog["games"]
    by_rank = game_by_rank(games)
    ensure_manifest()
    if args.add_entry_json:
        try:
            entry = json.loads(args.add_entry_json)
        except json.JSONDecodeError as exc:
            parser.error(f"--add-entry-json is invalid JSON: {exc}")
        if not isinstance(entry, dict):
            parser.error("--add-entry-json must be a JSON object")
        added, message = add_manifest_entry(entry, by_rank)
        print(message)
        return 0 if added else 2
    manifest = load_json(MANIFEST)
    downloads = manifest.get("downloads", [])
    test_downloads = manifest.get("testDownloads", [])
    eligible_total = 0
    for entry in downloads:
        try:
            rank = int(entry.get("rank", 0))
        except (AttributeError, TypeError, ValueError):
            continue
        source_name = "wos" if entry.get("sourceDiscovery") == "worldofspectrum-api" else "registered"
        if rank > args.limit or (selected_ranks is not None and rank not in selected_ranks):
            continue
        if args.source != "all" and source_name != args.source:
            continue
        if entry.get("rightsCategory") not in include_rights:
            continue
        _game, problem = verify_entry(entry, by_rank)
        if not problem:
            eligible_total += 1
    write_progress(progress_path, {"phase": "ready", "completed": 0, "total": eligible_total})
    completed_downloads = 0
    results: list[dict[str, str]] = [
        {
            "rank": str(game["rank"]),
            "title": game["title"],
            "kind": "",
            "status": "skipped-no-approved-download",
            "file": "",
            "source": game.get("researchQuery", game.get("sourcePage", "")),
            "downloadUrl": "",
            "rightsEvidence": "",
            "formats": "; ".join(
                f"{item.get('origin', 'File')}: {item.get('format', '')}"
                + (f" (×{item['fileCount']})" if item.get("fileCount", 1) > 1 else "")
                for item in game.get("assets", {}).get("availableFileFormats", [])
            ),
            "formatSource": game.get("assets", {}).get("formatSourceUrl", ""),
            "details": f"no authorized file in manifest; catalog status: {game['assets'].get('distributionStatus', 'unknown')}",
        }
        for game in games if selected_ranks is None or int(game["rank"]) in selected_ranks
    ]

    for game in games:
        relative = Path(game["mediaPolicy"]["localPath"])
        folder = (HERE.parent / relative).resolve()
        if MEDIA_ROOT.resolve() not in folder.parents:
            print(f"Refusing unsafe catalog path for rank {game['rank']}: {relative}", file=sys.stderr)
            return 2
        for child in (folder / "game", folder / "cover", folder / "screenshots", folder / "manual",
                      folder / "picture", folder / "audio", folder / "archive"):
            child.mkdir(parents=True, exist_ok=True)

    for entry in ([] if args.download_tests else downloads):
        try:
            entry_rank = int(entry.get("rank", 0))
        except (TypeError, ValueError):
            entry_rank = 0
        if selected_ranks is not None and entry_rank not in selected_ranks:
            continue
        entry_source = "wos" if entry.get("sourceDiscovery") == "worldofspectrum-api" else "registered"
        if entry_rank > args.limit:
            game = by_rank.get(entry_rank, {})
            results.append({
                "rank": str(entry_rank), "title": game.get("title", ""),
                "kind": str(entry.get("kind", "")), "status": "skipped-outside-scope",
                "file": "", "source": str(entry.get("sourcePage", "")),
                "downloadUrl": str(entry.get("url", "")),
                "rightsEvidence": str(entry.get("permissionUrl", "")),
                "formats": "", "formatSource": "",
                "details": f"rank is outside the configured first {args.limit} titles",
            })
            continue
        if args.source != "all" and entry_source != args.source:
            game = by_rank.get(entry_rank, {})
            results.append({
                "rank": str(entry_rank), "title": game.get("title", ""),
                "kind": str(entry.get("kind", "")), "status": "skipped-source-filter",
                "file": "", "source": str(entry.get("sourcePage", "")),
                "downloadUrl": str(entry.get("url", "")),
                "rightsEvidence": str(entry.get("permissionUrl", "")),
                "formats": "", "formatSource": "",
                "details": f"source {entry_source} was not selected",
            })
            continue
        game, problem = verify_entry(entry, by_rank)
        if problem:
            results.append({
                "rank": str(entry.get("rank", "")),
                "title": game.get("title", "") if game else "",
                "kind": str(entry.get("kind", "")),
                "status": "skipped-unverified",
                "file": "",
                "source": str(entry.get("sourcePage", "")),
                "downloadUrl": str(entry.get("url", "")),
                "rightsEvidence": str(entry.get("permissionUrl", "")),
                "formats": "",
                "formatSource": "",
                "details": problem,
            })
            continue

        if entry["rightsCategory"] not in include_rights:
            results.append({
                "rank": str(game["rank"]), "title": game["title"],
                "kind": entry["kind"], "status": "skipped-rights-filter",
                "file": "", "source": entry["sourcePage"],
                "downloadUrl": entry["url"], "rightsEvidence": entry["permissionUrl"],
                "formats": "", "formatSource": "",
                "details": f"category {entry['rightsCategory']} was not selected",
            })
            continue

        target_dir = Path(game["mediaPolicy"]["localPath"]) / entry["kind"]
        destination = (HERE.parent / target_dir / entry["filename"]).resolve()
        if MEDIA_ROOT.resolve() not in destination.parents:
            results.append({"rank": str(game["rank"]), "title": game["title"],
                            "kind": entry["kind"], "status": "skipped-unverified",
                            "file": "", "source": entry["sourcePage"],
                            "downloadUrl": entry["url"], "rightsEvidence": entry["permissionUrl"],
                            "formats": "", "formatSource": "",
                            "details": "destination escapes local-media"})
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)

        if not args.download:
            status, details = "ready", "run with --download to fetch this authorized entry"
        else:
            def track_file_progress(update: dict) -> None:
                write_progress(progress_path, {
                    **update,
                    "phase": update.get("phase", "transferring"),
                    "completed": completed_downloads,
                    "total": eligible_total,
                    "rank": int(game["rank"]),
                    "title": game["title"],
                    "filename": entry["filename"],
                })
            try:
                status, details = download(
                    entry, destination, replace_existing=args.force,
                    progress_callback=track_file_progress,
                )
            except DailyLimitReached as exc:
                results.append({"rank": str(game["rank"]), "title": game["title"],
                                "kind": entry["kind"], "status": "stopped-daily-limit",
                                "file": "", "source": entry["sourcePage"],
                                "downloadUrl": entry["url"], "rightsEvidence": entry["permissionUrl"],
                                "formats": "", "formatSource": "", "details": str(exc)})
                write_progress(progress_path, {"phase": "stopped", "completed": completed_downloads, "total": eligible_total, "title": game["title"], "filename": entry["filename"], "message": str(exc)})
                break
            except AccessRefusedError as exc:
                results.append({"rank": str(game["rank"]), "title": game["title"],
                                "kind": entry["kind"], "status": "stopped-access-refused",
                                "file": "", "source": entry["sourcePage"],
                                "downloadUrl": entry["url"], "rightsEvidence": entry["permissionUrl"],
                                "formats": "", "formatSource": "", "details": str(exc)})
                write_progress(progress_path, {"phase": "stopped", "completed": completed_downloads, "total": eligible_total, "title": game["title"], "filename": entry["filename"], "message": str(exc)})
                break
            completed_downloads += 1
            write_progress(progress_path, {
                "phase": "file-complete" if status in {"downloaded", "skipped-existing"} else "file-error",
                "completed": completed_downloads, "total": eligible_total,
                "rank": int(game["rank"]), "title": game["title"],
                "filename": entry["filename"], "message": details,
            })
        results.append({"rank": str(game["rank"]), "title": game["title"],
                        "kind": entry["kind"], "status": status,
                        "file": str(destination.relative_to(HERE.parent)),
                        "source": entry["sourcePage"], "downloadUrl": entry["url"],
                        "rightsEvidence": entry["permissionUrl"], "formats": "", "formatSource": "",
                        "details": details})

    if args.download_tests:
        for entry in test_downloads:
            game, problem = verify_test_entry(entry)
            common = {
                "rank": "test", "title": entry.get("title", ""),
                "kind": entry.get("kind", "game"), "file": "",
                "source": entry.get("sourcePage", ""), "downloadUrl": entry.get("url", ""),
                "rightsEvidence": entry.get("permissionUrl", ""),
                "formats": Path(entry.get("filename", "")).suffix.upper().lstrip("."),
                "formatSource": "", "details": "",
            }
            if problem:
                results.append({**common, "status": "skipped-unverified", "details": problem})
                continue
            if entry["rightsCategory"] not in include_rights:
                results.append({**common, "status": "skipped-rights-filter",
                                "details": f"category {entry['rightsCategory']} was not selected"})
                continue
            destination = (HERE.parent / entry["localPath"] / entry["kind"] / entry["filename"]).resolve()
            if MEDIA_ROOT.resolve() not in destination.parents:
                results.append({**common, "status": "skipped-unverified",
                                "details": "destination escapes games/local-media/"})
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not args.download:
                status, details = "ready", "run with --download-tests --download to fetch this open-license test title"
            else:
                try:
                    status, details = download(entry, destination, replace_existing=args.force)
                except DailyLimitReached as exc:
                    results.append({**common, "status": "stopped-daily-limit", "details": str(exc)})
                    break
                except AccessRefusedError as exc:
                    results.append({**common, "status": "stopped-access-refused", "details": str(exc)})
                    break
            results.append({**common, "status": status,
                            "file": str(destination.relative_to(HERE.parent)), "details": details})

    with REPORT.open("w", newline="", encoding="utf-8") as handle:
        columns = ["rank", "title", "kind", "status", "file", "source", "downloadUrl", "rightsEvidence", "formats", "formatSource", "details"]
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)

    write_progress(progress_path, {"phase": "finished", "completed": completed_downloads, "total": eligible_total})

    eligible = sum(item["status"] in {"ready", "downloaded"} for item in results)
    print(f"Configured scope: first {args.limit} ranked titles; source: {args.source}.")
    print(f"Prepared local folders for {len(games)} games under {MEDIA_ROOT}.")
    print(f"Catalog manifest entries: {len(downloads)}; open-license test entries: {len(test_downloads)}; eligible: {eligible}; report: {REPORT}")
    if not downloads:
        print("No media URLs were downloaded. All catalog releases currently lack cleared distribution rights.")
        print(f"Add authorized entries to {MANIFEST} before running with --download.")
    elif not args.download:
        print("Dry run only. Review the manifest and report, then rerun with --download.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
