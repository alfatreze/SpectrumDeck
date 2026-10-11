#!/usr/bin/env python3
"""Refresh per-title file-format metadata from the documented World of Spectrum API.

This reads metadata only. It does not download game images, media files, or artwork.
"""

from __future__ import annotations

import json
import hashlib
import csv
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from network_utils import AccessRefusedError, trusted_ssl_context, wait_for_request
from download_media import wos_approval_problem


HERE = Path(__file__).resolve().parent
CATALOG = HERE / "metadata" / "top-100-readers.json"
PAGE = HERE / "index.html"
MANIFEST = HERE / "local-media" / "download-manifest.json"
LINK_REPORT = HERE / "local-media" / "WOS_FILE_LINK_REPORT.csv"
API = "https://worldofspectrum.org/infoseek/api"
API_DOCS = "https://worldofspectrum.org/using-the-api/software"
ARCHIVE_ROOT = "https://worldofspectrum.org/"
USER_AGENT = "SpectrumDeckCatalogResearch/1.0 (metadata-only format lookup)"


def request_json(path: str, params: dict[str, str]) -> dict:
    query = urllib.parse.urlencode({"X-API-KEY": "test", **params})
    request = urllib.request.Request(
        f"{API}/{path}?{query}", headers={"User-Agent": USER_AGENT}
    )
    for attempt in range(2):
        wait_for_request(15)
        try:
            with urllib.request.urlopen(request, timeout=25, context=trusted_ssl_context()) as response:
                if response.status != 200:
                    raise RuntimeError(f"API returned HTTP {response.status}")
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500:
                raise AccessRefusedError(f"HTTP {exc.code}; stopping the entire metadata refresh without retry") from exc
            if attempt == 0 and 500 <= exc.code <= 599:
                time.sleep(max(60, retry_after_seconds(exc.headers.get("Retry-After"))))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 0:
                time.sleep(60)
                continue
            raise
    raise RuntimeError("API request failed after one retry")


def retry_after_seconds(value: str | None) -> float:
    if not value:
        return 0
    try:
        return max(0, float(value))
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime
            return max(0, parsedate_to_datetime(value).timestamp() - time.time())
        except (TypeError, ValueError, OverflowError):
            return 0


def norm(value: str) -> str:
    value = value.casefold().replace("’", "'").replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", value)


def lookup_archive_record(game: dict) -> tuple[int, str] | None:
    """Resolve a record only after confirming its returned title matches the catalog."""
    saved_id = game.get("archiveRecordId")
    if saved_id:
        data = request_json("software", {"id": str(saved_id), "limit": "1"})
        matching = [item for item in data.get("titles") or [] if str(item.get("id", "")) == str(saved_id)]
        if matching and norm(matching[0].get("title", "")) == norm(game["title"]):
            item = matching[0]
            return int(item["id"]), str(item.get("availability_text") or "unknown").strip()

    data = request_json("software", {"title": game["title"], "limit": "100"})
    titles = data.get("titles") or []
    exact = [item for item in titles if norm(item.get("title", "")) == norm(game["title"])]
    if not exact:
        return None
    publisher = norm(game.get("publisher", ""))
    same_publisher = [
        item for item in exact
        if any(norm(p.get("name", "")) == publisher for p in item.get("publishers", []))
    ]
    item = (same_publisher or exact)[0]
    return int(item["id"]), str(item.get("availability_text") or "unknown").strip()


def remove_unverified_archive_entries(rank: int) -> None:
    """Discard old API links for a title if its archive record cannot be matched."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    downloads = manifest.setdefault("downloads", [])
    downloads[:] = [
        entry for entry in downloads
        if not (
            isinstance(entry, dict)
            and entry.get("sourceDiscovery") == "worldofspectrum-api"
            and str(entry.get("rank", "")) == str(rank)
        )
    ]
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def get_archive_files(archive_id: int) -> tuple[list[dict[str, str | int]], list[dict[str, str]]]:
    data = request_json("software_versions", {"sid": str(archive_id), "files": "1"})
    collected: dict[tuple[str, str], int] = {}
    files: list[dict[str, str]] = []
    for version in data.get("versions", []):
        for file_info in version.get("files") or []:
            format_name = str(file_info.get("format") or "").strip()
            if not format_name:
                continue
            origin = str(file_info.get("origin") or "File").strip()
            key = (origin, format_name)
            collected[key] = collected.get(key, 0) + 1
            location = file_info.get("file_id")
            if location is not None and str(location).strip():
                files.append({
                    "origin": origin,
                    "format": format_name,
                    "fileId": str(location).strip(),
                    "versionId": str(version.get("id") or ""),
                })
    formats = [
        {"origin": origin, "format": format_name, "fileCount": count}
        for (origin, format_name), count in sorted(collected.items())
    ]
    return formats, files


def resolve_file_location(location: str) -> str | None:
    """Resolve only API locations that are complete HTTPS URLs or root paths."""
    parsed = urllib.parse.urlsplit(location)
    if parsed.scheme:
        if parsed.scheme != "https" or not parsed.hostname:
            return None
        host = parsed.hostname.lower()
        if host != "worldofspectrum.org" and not host.endswith(".worldofspectrum.org"):
            return None
        return location
    if location.startswith("/") and not location.startswith("//"):
        return urllib.parse.urljoin(ARCHIVE_ROOT, location)
    return None


def file_extension(url: str, format_name: str) -> str:
    path_extension = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).suffix.lower()
    if path_extension:
        return path_extension
    normalized = format_name.casefold()
    known = (
        ("perfect tzx", ".tzx"), ("pzx", ".pzx"),
        ("non-tzx) tap", ".tap"), ("tap tape", ".tap"),
        ("z80 snapshot", ".z80"), ("sna snapshot", ".sna"),
        ("szx snapshot", ".szx"), ("+3 disk image", ".dsk"),
        ("pdf document", ".pdf"), ("text document", ".txt"),
        ("screen dump", ".scr"), ("ay music", ".ay"), ("mp3 music", ".mp3"),
    )
    return next((extension for label, extension in known if label in normalized), "")


def asset_kind(format_name: str) -> str:
    normalized = format_name.casefold()
    if "screen dump" in normalized:
        return "screenshots"
    if "picture" in normalized:
        return "picture"
    if "pdf document" in normalized or "text document" in normalized:
        return "manual"
    if "music" in normalized or "audio" in normalized:
        return "audio"
    if any(label in normalized for label in ("tape", "disk image", "snapshot")):
        return "game"
    return "archive"


def make_manifest_entry(game: dict, file_info: dict[str, str], source_page: str) -> dict | None:
    url = resolve_file_location(file_info["fileId"])
    if not url:
        return None
    extension = file_extension(url, file_info["format"])
    if extension not in {
        ".tap", ".tzx", ".pzx", ".sna", ".z80", ".szx", ".dsk", ".trd",
        ".udi", ".img", ".mgt", ".scl", ".mdr", ".scr", ".rzx", ".ay",
        ".mp3", ".zip", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf", ".txt",
    }:
        return None
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    title_slug = re.sub(r"[^a-z0-9]+", "-", game["title"].casefold()).strip("-")[:48] or "spectrum-game"
    filename = f"{int(game['rank']):03d}-{title_slug}-{digest}{extension}"
    display_location = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).name
    return {
        "rank": int(game["rank"]),
        "kind": asset_kind(file_info["format"]),
        "rightsCategory": "commercial",
        "rightsBasis": "rights-holder-permission",
        "license": "",
        "sourcePage": source_page,
        "permissionUrl": "local:rights/rights-permission.md#GRANT-2026-AGW-001",
        "url": url,
        "filename": filename,
        "sha256": "",
        "sourceNote": f"World of Spectrum API: {file_info['origin']} · {file_info['format']}" + (f" · {display_location}" if display_location else ""),
        "sourceDiscovery": "worldofspectrum-api",
        "archiveFileId": file_info["fileId"],
        "archiveRecordId": str(game["archiveRecordId"]),
        "archiveRecordTitle": game["title"],
        "archiveTitleVerified": True,
    }


def sync_manifest_entries(game: dict, files: list[dict[str, str]], availability: str) -> tuple[int, list[dict[str, str]]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    downloads = manifest.setdefault("downloads", [])
    rank = int(game["rank"])
    downloads[:] = [
        entry for entry in downloads
        if not (
            isinstance(entry, dict)
            and entry.get("sourceDiscovery") == "worldofspectrum-api"
            and str(entry.get("rank", "")) == str(rank)
        )
    ]
    source_page = f"https://worldofspectrum.org/software?id={int(game['archiveRecordId']):07d}"
    added = 0
    report: list[dict[str, str]] = []
    existing_keys = {
        (str(entry.get("rank", "")), entry.get("url"))
        for entry in downloads if isinstance(entry, dict)
    }
    for file_info in files:
        row = {
            "rank": str(rank),
            "title": game["title"],
            "availability": availability,
            "sourcePage": source_page,
            "archiveFileId": file_info["fileId"],
            "origin": file_info["origin"],
            "format": file_info["format"],
            "versionId": file_info["versionId"],
            "status": "",
            "downloadUrl": "",
            "details": "",
        }
        # The archive FAQ distinguishes titles available for distribution from
        # titles whose rights holder denied distribution. Do not turn denied or
        # unknown records into download links, even when metadata lists old files.
        if availability.casefold() != "available":
            row.update(status="excluded-source-availability", details="Availability is not exactly Available")
            report.append(row)
            continue
        if game.get("commercialRelease") is not True:
            row.update(status="excluded-rights-category", details="Catalog does not classify this release as commercial")
            report.append(row)
            continue
        entry = make_manifest_entry(game, file_info, source_page)
        if entry is None:
            resolved = resolve_file_location(file_info["fileId"])
            if not resolved:
                row.update(status="unresolved-location", details="file_id is not an HTTPS URL or root-relative World of Spectrum path")
            else:
                row.update(status="unsupported-file-format", downloadUrl=resolved, details="No safe supported filename extension could be determined")
            report.append(row)
            continue
        if (str(rank), entry["url"]) in existing_keys:
            row.update(status="already-in-manifest", downloadUrl=entry["url"])
            report.append(row)
            continue
        downloads.append(entry)
        existing_keys.add((str(rank), entry["url"]))
        added += 1
        row.update(status="added-to-manifest", downloadUrl=entry["url"])
        report.append(row)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return added, report


def write_link_report(rows: list[dict[str, str]]) -> None:
    fields = ["rank", "title", "availability", "sourcePage", "archiveFileId", "origin", "format", "versionId", "status", "downloadUrl", "details"]
    with LINK_REPORT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def update_embedded_page(games: list[dict]) -> None:
    page = PAGE.read_text(encoding="utf-8")
    serialized = json.dumps(games, ensure_ascii=False, separators=(",", ":"))
    serialized = serialized.replace("</", "<\\/")
    pattern = re.compile(r"const GAMES = \[[^\n]*\];")
    updated, count = pattern.subn("const GAMES = " + serialized + ";", page, count=1)
    if count != 1:
        raise RuntimeError("Could not locate the catalog data block in games/index.html")
    PAGE.write_text(updated, encoding="utf-8")


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100, help="refresh the first N ranked catalog titles (1-100)")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    all_games = catalog["games"]
    games = all_games[:args.limit]
    checked = 0
    failures = 0
    successful_lookups = 0
    manifest_added = 0
    link_report: list[dict[str, str]] = []
    approval_problem = wos_approval_problem()
    for index, game in enumerate(games):
        try:
            archive_record = lookup_archive_record(game)
            if archive_record is None:
                remove_unverified_archive_entries(int(game["rank"]))
                game.pop("archiveRecordId", None)
                game["assets"]["availableFileFormats"] = []
                game["assets"]["formatCheckStatus"] = "no-exact-title-match"
                game["assets"]["formatEvidenceUrl"] = game.get("researchQuery", "")
                game["assets"]["formatSourceUrl"] = API_DOCS
                print(f"[{game['rank']:03}] {game['title']}: no exact archive title match")
            else:
                archive_id, availability = archive_record
                formats, archive_files = get_archive_files(archive_id)
                game["archiveRecordId"] = str(archive_id)
                game["assets"]["archiveAvailability"] = availability
                game["assets"]["availableFileFormats"] = formats
                game["assets"]["formatCheckStatus"] = "checked" if formats else "no-files-listed"
                game["assets"]["formatEvidenceUrl"] = f"https://worldofspectrum.org/infoseekid.cgi?id={archive_id:07d}"
                game["assets"]["formatSourceUrl"] = API_DOCS
                if approval_problem:
                    source_page = f"https://worldofspectrum.org/software?id={archive_id:07d}"
                    link_report.extend({
                        "rank": str(game["rank"]), "title": game["title"],
                        "availability": availability, "sourcePage": source_page,
                        "archiveFileId": item["fileId"], "origin": item["origin"],
                        "format": item["format"], "versionId": item["versionId"],
                        "status": "approval-blocked", "downloadUrl": "",
                        "details": approval_problem,
                    } for item in archive_files)
                    print(f"[{game['rank']:03}] {game['title']}: metadata checked; manifest import blocked: {approval_problem}")
                else:
                    added, rows = sync_manifest_entries(game, archive_files, availability)
                    manifest_added += added
                    link_report.extend(rows)
                    if availability.casefold() != "available":
                        print(f"[{game['rank']:03}] {game['title']}: {availability}; file links not added")
                    else:
                        unresolved = sum(row["status"] in {"unresolved-location", "unsupported-file-format"} for row in rows)
                        print(f"[{game['rank']:03}] {game['title']}: {len(archive_files)} file records; {added} direct links added; {unresolved} locations need review")
                print(f"[{game['rank']:03}] {game['title']}: " + (
                    ", ".join(sorted({item['format'] for item in formats})) if formats else "no formats listed"
                ))
            checked += 1
            successful_lookups += 1
            game["assets"].pop("formatLookupError", None)
        except AccessRefusedError as exc:
            print(f"Stopping metadata refresh: {exc}", file=sys.stderr)
            return 1
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            game["assets"]["formatCheckStatus"] = "lookup-error"
            game["assets"]["formatLookupError"] = str(exc)[:300]
            print(f"[{game['rank']:03}] {game['title']}: lookup error: {exc}", file=sys.stderr)
            failures += 1
    if successful_lookups == 0:
        print("No source API lookups succeeded; leaving the catalog files unchanged.", file=sys.stderr)
        return 1

    catalog["archiveFileFormatsSource"] = API_DOCS
    catalog["archiveFileFormatsCheckedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_embedded_page(all_games)
    write_link_report(link_report)
    print(f"Updated {checked} of the first {args.limit} catalog entries; lookup errors: {failures}.")
    print(f"Metadata saved to {CATALOG} and reflected in {PAGE}.")
    print(f"Manifest updated with {manifest_added} exact World of Spectrum file URLs.")
    print(f"Full per-file discovery results, including unresolved file_id values and excluded titles, are in {LINK_REPORT}.")
    print("This refresh records metadata and URLs only; it does not fetch media files.")
    return 0 if checked else 1


if __name__ == "__main__":
    raise SystemExit(main())
