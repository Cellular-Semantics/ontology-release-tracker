"""Collect releases and dependencies for the repos in tracker.yaml."""

from __future__ import annotations

import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import yaml

from .deps import RawDep, dead_makefile_urls, parse_makefile, parse_odk
from .github import GitHub
from .graph import plan, release_layers
from .urls import Registry

ONT = "src/ontology"


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def load_config(path: Path) -> dict:
    cfg = yaml.safe_load(path.read_text())
    repos = []
    for g in cfg["groups"]:
        for r in g["repos"]:
            repos.append({**r, "group": g["name"]})
    ids = [r["id"] for r in repos]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise SystemExit(f"tracker.yaml: duplicate ids {sorted(dup)}")
    return {**cfg, "repos": repos}


def _release(r: dict) -> dict:
    return {"tag": r["tag_name"], "name": r.get("name") or r["tag_name"],
            "date": r.get("published_at") or r["created_at"], "url": r["html_url"],
            "prerelease": r["prerelease"]}


def collect_repo(gh: GitHub, r: dict) -> dict:
    full = r["repo"]
    meta = gh.repo(full)
    out = {k: r.get(k) for k in ("id", "label", "kind", "group", "repo", "note")}
    out["url"] = f"https://github.com/{full}"
    if not meta or meta.get("private"):
        out.update(missing=True, status="not accessible", releases=[], raw_deps=[])
        log(f"  {full}: not accessible, skipped")
        return out
    branch = meta["default_branch"]
    rels = sorted((_release(x) for x in gh.releases(full) if not x["draft"]),
                  key=lambda x: x["date"], reverse=True)
    # latest full release; a repo that only has pre-releases uses its newest one
    latest = next((x for x in rels if not x["prerelease"]), rels[0] if rels else None)
    out.update(
        description=meta.get("description"), default_branch=branch, archived=meta.get("archived", False),
        releases=rels[:60], release_count=len(rels), latest_release=latest,
        head=gh.last_commit(full, branch),
        ahead_by=gh.ahead_by(full, latest["tag"], branch) if latest else None,
        ci=gh.latest_run(full, branch),
    )
    if len(rels) >= 2:
        recent = rels[:7]
        gaps = sorted(
            (datetime.fromisoformat(a["date"]) - datetime.fromisoformat(b["date"])).days
            for a, b in zip(recent, recent[1:])
        )
        out["cadence_days"] = gaps[len(gaps) // 2]

    listing = gh.contents(full, ONT, branch) or []
    raw: list[RawDep] = []
    odk_files = []
    for name in listing:
        if name.endswith("-odk.yaml"):
            odk_files.append(f"{ONT}/{name}")
            raw += parse_odk(gh.file(full, f"{ONT}/{name}", branch) or "")
        elif name.endswith(".Makefile"):
            odk_files.append(f"{ONT}/{name}")
            text = gh.file(full, f"{ONT}/{name}", branch) or ""
            raw += parse_makefile(text)
            out.setdefault("ignored_urls", []).extend(
                {"file": f"{ONT}/{name}", "url": u} for u in dead_makefile_urls(text))
    out["odk_files"] = odk_files
    out["raw_deps"] = raw
    out["committed"] = {
        d: set(gh.contents(full, f"{ONT}/{d}", branch) or []) for d in ("imports", "components")
    } if odk_files else {"imports": set(), "components": set()}
    log(f"  {full}: {len(rels)} releases, {len(raw)} dependency URLs")
    return out


def _lands(rd: RawDep) -> str | None:
    """The file a dependency becomes in the downstream: the ODK import/component
    file, or the target of the Makefile rule that downloads it."""
    return rd.file or (rd.name.split()[0] if rd.via == "makefile" and rd.name else None)


def _landing_file(rd: RawDep, resolved_path: str | None, committed: dict) -> str | None:
    """The committed repo file a dependency lands in, if there is one."""
    if rd.file:
        d, base = PurePosixPath(rd.file).parent.name, PurePosixPath(rd.file).name
        return rd.file if base in committed.get(d, set()) else None
    for p in (_lands(rd), resolved_path):
        if p and "%" not in p:
            base = PurePosixPath(p).name
            for d in ("components", "imports"):
                if base in committed.get(d, set()):
                    return f"{ONT}/{d}/{base}"
    return None


def collect(config_path: Path, cache_dir: Path | None, workers: int = 8) -> dict:
    cfg = load_config(config_path)
    gh = GitHub(cache_dir)
    reg = Registry(cfg["repos"])
    log(f"collecting {len(cfg['repos'])} repos")
    with ThreadPoolExecutor(workers) as ex:
        repos = list(ex.map(lambda r: collect_repo(gh, r), cfg["repos"]))
    by_id = {r["id"]: r for r in repos}

    # --- resolve dependency URLs to links between tracked repos ---
    links = []
    for r in repos:
        external = {}
        for rd in r.get("raw_deps", []):
            hit = reg.resolve(rd.url)
            if not hit:
                continue
            target, res = hit
            if target == r["id"]:
                continue
            if target is None:
                if not res.repo.startswith("obo:"):
                    external.setdefault(res.repo, set()).add(res.pin)
                continue
            links.append({
                "from": target, "to": r["id"], "pin": res.pin, "ref": res.ref, "path": res.path,
                "url": rd.url, "via": rd.via, "name": rd.name, "kind": rd.kind, "lands": _lands(rd),
                "file": _landing_file(rd, res.path, r["committed"]),
            })
        r["external"] = [{"repo": k, "pins": sorted(v)} for k, v in sorted(external.items())]
    for e in cfg.get("extra_edges") or []:
        links.append({"from": e["from"], "to": e["to"], "pin": e["pin"], "ref": e.get("ref"),
                      "path": e.get("path"), "url": e.get("url"), "via": "tracker.yaml",
                      "name": e.get("note"), "file": e.get("file"),
                      "kind": e.get("kind", "content"), "lands": e.get("file")})
    # one link per (from, to, pin, path); prefer the one that knows its landing file
    # (the same URL often appears in both the ODK config and the Makefile)
    uniq = {}
    for lk in links:
        k = (lk["from"], lk["to"], lk["pin"], lk["path"])
        prev = uniq.get(k)
        if prev is None or (lk["file"] and not prev["file"]):
            if prev and prev["kind"] == "content":
                lk["kind"] = "content"
            uniq[k] = lk
        elif lk["kind"] == "content":
            prev["kind"] = "content"
    links = list(uniq.values())

    # --- staleness per link ---
    def stamp(lk):
        up, down = by_id[lk["from"]], by_id[lk["to"]]
        if lk["pin"] in ("purl", "release"):
            rel = up.get("latest_release")
            lk["upstream_changed"] = rel["date"] if rel else None
            lk["upstream_version"] = rel["tag"] if rel else None
        elif lk["pin"] == "branch" and not up.get("missing"):
            c = gh.last_commit(up["repo"], lk["ref"], lk["path"])
            lk["upstream_changed"] = c["date"] if c else None
            lk["upstream_version"] = f"{lk['ref']}@{c['sha']}" if c else None
        elif lk["pin"] == "pinned":
            # a fixed tag: stale when the upstream has released since
            rel = up.get("latest_release")
            lk["upstream_changed"] = rel["date"] if rel else None
            lk["upstream_version"] = rel["tag"] if rel else None
        else:
            lk["upstream_changed"] = lk["upstream_version"] = None
        # Makefile URLs are fetched at build time (usually .PHONY targets; a committed
        # copy may be a stub), so the downstream takes them in at its release. ODK
        # imports/components are committed, so their last commit is the refresh.
        if lk["file"] and lk["via"] != "makefile" and not down.get("missing"):
            c = gh.last_commit(down["repo"], down["default_branch"], lk["file"])
            lk["refreshed"], lk["refreshed_by"] = (c["date"], "commit") if c else (None, None)
        else:
            rel = down.get("latest_release")
            lk["refreshed"], lk["refreshed_by"] = (rel["date"], "release") if rel else (None, None)
        lk["stale"] = (lk["upstream_changed"] > lk["refreshed"]
                       if lk["upstream_changed"] and lk["refreshed"] else None)
        if lk["pin"] == "pinned":
            norm = lambda t: (t or "").lstrip("v")
            known = lk["ref"] and "$" not in lk["ref"] and lk["upstream_version"]
            lk["stale"] = norm(lk["ref"]) != norm(lk["upstream_version"]) if known else None
        return lk

    with ThreadPoolExecutor(workers) as ex:
        links = list(ex.map(stamp, links))

    edges_by = defaultdict(list)
    for lk in links:
        edges_by[(lk["from"], lk["to"], lk["pin"])].append(lk)
    edges = [{"from": a, "to": b, "pin": p, "stale": any(x["stale"] for x in ls),
              "kind": "content" if any(x["kind"] == "content" for x in ls) else "import",
              "links": sorted(ls, key=lambda x: (x["path"] or "", x["file"] or ""))}
             for (a, b, p), ls in sorted(edges_by.items())]

    # --- per-repo status ---
    for r in repos:
        r.pop("raw_deps", None)
        r.pop("committed", None)
        if r.get("missing"):
            continue
        stale_in = sorted({e["from"] for e in edges if e["to"] == r["id"] and e["stale"]})
        r["stale_inputs"] = stale_in
        if stale_in:
            r["status"] = "stale inputs"
        elif not r.get("latest_release"):
            r["status"] = "no releases"
        elif r.get("ahead_by"):
            r["status"] = "unreleased changes"
        else:
            r["status"] = "up to date"

    ids = [r["id"] for r in repos]
    layers, cycles = release_layers(ids, edges)
    plans = {i: {"direct": plan(i, links, full=False), "full": plan(i, links, full=True)} for i in ids}

    # --- untracked ODK repos in the discovery orgs ---
    tracked = {r["repo"].lower() for r in cfg["repos"]}
    excluded = {x.lower() for x in cfg.get("exclude") or []}
    untracked = []
    for org in cfg.get("discover_orgs") or []:
        for m in gh.org_repos(org):
            full = m["full_name"]
            if full.lower() in tracked | excluded or m.get("archived") or m.get("private"):
                continue
            if m.get("language") != "Makefile" and "ontology" not in m["name"].lower():
                continue
            names = gh.contents(full, ONT) or []
            if any(n.endswith("-odk.yaml") for n in names):
                untracked.append({"repo": full, "url": m["html_url"], "description": m.get("description"),
                                  "pushed_at": m.get("pushed_at")})

    log(f"done: {gh.calls} API calls, {gh.not_modified} answered from cache")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "groups": [g["name"] for g in cfg["groups"]],
        "repos": repos, "edges": edges, "layers": layers, "cycles": cycles,
        "plans": plans, "untracked": sorted(untracked, key=lambda x: x["repo"].lower()),
    }
