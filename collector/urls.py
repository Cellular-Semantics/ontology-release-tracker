"""Resolve a dependency URL to a tracked repo, and say how it is pinned.

Pins:
  purl     OBO PURL: resolves to the upstream's latest release
  release  GitHub `releases/latest/download/<asset>`: the latest release
  branch   a raw file from a branch head (`main`, `master`, a feature branch)
  pinned   a fixed tag or version (`releases/download/<tag>/…`, `v$(VERSION)`)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

PINS = ("purl", "release", "branch", "pinned")

_TAGLIKE = re.compile(r"^v?\d{4}-\d{2}-\d{2}$|^v\d+(\.\d+)*$")


@dataclass(frozen=True)
class Resolved:
    repo: str  # owner/name, as found in the URL (case preserved)
    pin: str
    ref: str | None  # branch or tag, if the URL names one
    path: str | None  # file path in the repo, or release asset name, or PURL remainder


def _ref_pin(ref: str) -> str:
    if "$" in ref or _TAGLIKE.match(ref):
        return "pinned"
    return "branch"


def _split_ref(parts: list[str]) -> tuple[str, list[str]]:
    """parts start at the ref; handle refs/heads/<b> and refs/tags/<t>."""
    if len(parts) >= 3 and parts[0] == "refs" and parts[1] in ("heads", "tags"):
        return parts[2], parts[3:]
    return parts[0], parts[1:]


def resolve_github(url: str) -> Resolved | None:
    """GitHub raw / release URLs. Returns None for anything else (issues, blobs, repo pages)."""
    u = urlsplit(url.strip().strip("\"'"))
    parts = [p for p in u.path.split("/") if p]
    host = u.netloc.lower()
    if host == "raw.githubusercontent.com" and len(parts) >= 3:
        owner, name, rest = parts[0], parts[1], parts[2:]
        ref, path = _split_ref(rest)
        return Resolved(f"{owner}/{name}", _ref_pin(ref), ref, "/".join(path) or None)
    if host == "github.com" and len(parts) >= 5:
        owner, name, kind, rest = parts[0], parts[1], parts[2], parts[3:]
        if kind == "raw":
            ref, path = _split_ref(rest)
            return Resolved(f"{owner}/{name}", _ref_pin(ref), ref, "/".join(path) or None)
        if kind == "releases" and rest[:2] == ["latest", "download"] and len(rest) >= 3:
            return Resolved(f"{owner}/{name}", "release", None, "/".join(rest[2:]))
        if kind == "releases" and rest[0] == "download" and len(rest) >= 3:
            return Resolved(f"{owner}/{name}", "pinned", rest[1], "/".join(rest[2:]))
    return None


def resolve_purl(url: str) -> tuple[str, str] | None:
    """purl.obolibrary.org/obo/<id>.owl or /obo/<id>/<rest> -> (obo id, rest)."""
    u = urlsplit(url.strip().strip("\"'"))
    if u.netloc.lower() != "purl.obolibrary.org":
        return None
    parts = [p for p in u.path.split("/") if p]
    if len(parts) < 2 or parts[0] != "obo":
        return None
    if len(parts) == 2:
        m = re.match(r"^([A-Za-z0-9_]+)(?:-base|-full|-simple)?\.(owl|obo|json)$", parts[1])
        return (m.group(1).lower(), parts[1]) if m else None
    return parts[1].lower(), "/".join(parts[2:])


class Registry:
    """Maps GitHub repos and OBO ids to tracked repo ids."""

    def __init__(self, repos: list[dict]):
        self.by_repo = {r["repo"].lower(): r["id"] for r in repos}
        self.by_obo = {}
        for r in repos:
            for o in r.get("obo", []) or []:
                self.by_obo[o.lower()] = r["id"]

    def resolve(self, url: str) -> tuple[str, Resolved] | tuple[None, Resolved] | None:
        """(tracked id or None, Resolved). None if the URL is not a recognised dependency URL."""
        gh = resolve_github(url)
        if gh:
            return self.by_repo.get(gh.repo.lower()), gh
        pu = resolve_purl(url)
        if pu:
            obo, rest = pu
            return self.by_obo.get(obo), Resolved(f"obo:{obo}", "purl", None, rest)
        return None
