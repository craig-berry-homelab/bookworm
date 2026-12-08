"""
Module Name: earworms.py
Author: AuralArchivist
Created: December 5, 2026
Last Modified: December 5, 2026
Description:
    Earworms: other products related to Bookworm, listed in earworms.json at
    the repository root. Each entry names a GitHub repository; its latest
    published release is looked up and shown as the product's version. When a
    release newer than the last one seen comes out, the product is flagged as
    updated (with the previous version) for a few days.

Location:
    /services/earworms.py
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from core import http
from core.logging import get_module_logger
from core.paths import get_path_resolver

logger = get_module_logger("Services.Earworms")

REFERENCES_FILE = Path(__file__).resolve().parents[1] / "earworms.json"
GITHUB_LATEST_RELEASE_URL = "https://api.github.com/repos/{repo}/releases/latest"
CACHE_TTL_SECONDS = 30 * 60
NEW_RELEASE_DAYS = 7
_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

_lock = threading.Lock()
_cache: Dict[str, Any] = {"fetched_at": 0.0, "products": None}


def _version_key(version: str) -> Tuple[Tuple[int, ...], int]:
    """Sortable form of '1.2.0' or '1.2.0-beta'; a pre-release sorts before its release."""
    match = re.match(r"v?(\d+(?:\.\d+)*)(.*)", (version or "").strip())
    if not match:
        return (), 0
    numbers = [int(part) for part in match.group(1).split(".")]
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return tuple(numbers), 0 if match.group(2) else 1


def load_references(path: Path = REFERENCES_FILE) -> List[Dict[str, str]]:
    """Read the product list, skipping entries without a valid name and owner/repo."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("Earworms reference file not found", extra={"path": str(path)})
        return []
    except (OSError, ValueError) as exc:
        logger.error(f"Could not read earworms reference file: {exc}")
        return []

    products = []
    for entry in data.get("products") or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        repo = str(entry.get("repo") or "").strip()
        if not name or not _REPO_PATTERN.match(repo):
            logger.warning("Skipping invalid earworms entry", extra={"entry_name": name, "repo": repo})
            continue
        products.append({
            "name": name,
            "repo": repo,
            "description": str(entry.get("description") or "").strip(),
        })
    return products


def _state_file() -> str:
    return os.path.join(get_path_resolver().get_cache_dir(), "earworms_state.json")


def _load_state() -> Dict[str, Any]:
    try:
        with open(_state_file(), "r", encoding="utf-8") as handle:
            state = json.load(handle)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    path = _state_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        logger.warning(f"Could not save earworms state: {exc}")


def _fetch_latest_release(repo: str) -> Dict[str, Any]:
    """Latest published release of a GitHub repo, or an error description."""
    try:
        resp = http.get(
            GITHUB_LATEST_RELEASE_URL.format(repo=repo),
            headers={"Accept": "application/vnd.github+json"},
            timeout=10,
        )
    except requests.RequestException as exc:
        logger.warning(f"Could not reach GitHub for {repo}: {exc.__class__.__name__}")
        return {"error": "Could not reach GitHub"}
    if resp.status_code == 404:
        return {"error": "No releases published"}
    if not resp.ok:
        return {"error": f"GitHub returned {resp.status_code}"}
    data = resp.json()
    tag = str(data.get("tag_name") or "").strip()
    return {
        "version": tag.lstrip("vV") or None,
        "release_name": data.get("name") or tag,
        "release_url": data.get("html_url") or f"https://github.com/{repo}/releases",
        "published_at": data.get("published_at"),
    }


def _apply_state(product: Dict[str, Any], state: Dict[str, Any], now: datetime) -> bool:
    """Compare a product's version with the last seen one; return True if state changed."""
    version = product.get("version")
    entry = state.get(product["repo"]) or {}
    changed = False
    if version:
        seen = entry.get("version")
        if seen is None:
            entry = {"version": version, "first_seen_at": now.isoformat()}
            changed = True
        elif seen != version and _version_key(version) > _version_key(seen):
            entry = {
                "version": version,
                "previous_version": seen,
                "first_seen_at": now.isoformat(),
                "updated_at": now.isoformat(),
            }
            changed = True
        state[product["repo"]] = entry

    updated_at = entry.get("updated_at")
    is_new = False
    if updated_at and entry.get("version") == version:
        try:
            is_new = now - datetime.fromisoformat(updated_at) < timedelta(days=NEW_RELEASE_DAYS)
        except ValueError:
            is_new = False
    product["is_new"] = is_new
    product["previous_version"] = entry.get("previous_version") if is_new else None
    product["updated_at"] = updated_at if is_new else None
    return changed


def get_earworms(force: bool = False) -> Dict[str, Any]:
    """Product list with the latest release of each, cached for CACHE_TTL_SECONDS."""
    with _lock:
        age = time.time() - _cache["fetched_at"]
        if not force and _cache["products"] is not None and age < CACHE_TTL_SECONDS:
            return {"products": _cache["products"], "checked_at": _cache["checked_at"]}

        now = datetime.now(timezone.utc)
        state = _load_state()
        state_changed = False
        products = []
        for ref in load_references():
            product = dict(ref)
            product["repo_url"] = f"https://github.com/{ref['repo']}"
            release = _fetch_latest_release(ref["repo"])
            product.update({
                "version": release.get("version"),
                "release_name": release.get("release_name"),
                "release_url": release.get("release_url") or product["repo_url"] + "/releases",
                "published_at": release.get("published_at"),
                "error": release.get("error"),
            })
            if product["error"] and ref["repo"] in state:
                # GitHub unreachable: fall back to the last version we saw.
                product["version"] = state[ref["repo"]].get("version")
            state_changed |= _apply_state(product, state, now)
            products.append(product)

        if state_changed:
            _save_state(state)
        _cache.update({"fetched_at": time.time(), "products": products, "checked_at": now.isoformat()})
        return {"products": products, "checked_at": now.isoformat()}
