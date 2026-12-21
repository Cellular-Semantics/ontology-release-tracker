"""Read dependency URLs out of an ODK repo's config and custom Makefile."""

from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

PURL = "http://purl.obolibrary.org/obo/{id}.owl"
_URL = re.compile(r"https?://[^\s\"'<>()|,;\\`]+")


@dataclass(frozen=True)
class RawDep:
    url: str
    via: str  # import | component | makefile
    name: str | None  # import id, component filename, or Makefile variable
    file: str | None  # repo path of the file it lands in, when known


def parse_odk(text: str) -> list[RawDep]:
    d = yaml.safe_load(text) or {}
    out: list[RawDep] = []
    for p in ((d.get("import_group") or {}).get("products") or []):
        iid = p.get("id")
        if not iid:
            continue
        url = p.get("mirror_from") or PURL.format(id=iid)
        out.append(RawDep(url, "import", iid, f"src/ontology/imports/{iid}_import.owl"))
    for p in ((d.get("components") or {}).get("products") or []):
        fn = p.get("filename")
        srcs = p.get("sources") or ([p["source"]] if p.get("source") else [])
        for s in srcs:
            if isinstance(s, str):
                out.append(RawDep(s, "component", fn, f"src/ontology/components/{fn}" if fn else None))
    return out


def odk_meta(text: str) -> dict:
    d = yaml.safe_load(text) or {}
    return {k: d.get(k) for k in ("id", "title", "github_org", "repo", "git_main_branch")}


def parse_makefile(text: str) -> list[RawDep]:
    """GitHub/PURL URLs on non-comment lines. The variable name is kept when the line assigns one."""
    out: list[RawDep] = []
    seen: set[str] = set()
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        var = None
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*[:?+]?=", s)
        if m:
            var = m.group(1)
        for url in _URL.findall(s):
            url = url.rstrip(".:")
            if url in seen:
                continue
            seen.add(url)
            out.append(RawDep(url, "makefile", var, None))
    return out
