"""Small GitHub REST client with an on-disk ETag cache.

Conditional requests answered 304 don't count against the rate limit, so a nightly
rebuild with a warm cache is cheap. The token comes from GITHUB_TOKEN, GH_TOKEN or
`gh auth token`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

API = "https://api.github.com"


def _token() -> str | None:
    for k in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    if shutil.which("gh"):
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


class GitHub:
    def __init__(self, cache_dir: Path | None = None):
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "ontology-release-tracker"}
        tok = _token()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        else:
            print("warning: no GitHub token; unauthenticated rate limit is 60/hour", file=sys.stderr)
        self.http = httpx.Client(base_url=API, headers=headers, timeout=60, follow_redirects=True)
        self.cache = cache_dir
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)
        self.calls = 0
        self.not_modified = 0

    def _get(self, path: str, params: dict | None = None, raw: bool = False):
        key = hashlib.sha256(json.dumps([path, params, raw], sort_keys=True).encode()).hexdigest()
        cf = self.cache / f"{key}.json" if self.cache else None
        cached = json.loads(cf.read_text()) if cf and cf.exists() else None
        headers = {}
        if raw:
            headers["Accept"] = "application/vnd.github.raw"
        if cached and cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]
        self.calls += 1
        r = self.http.get(path, params=params, headers=headers)
        if r.status_code == 304 and cached:
            self.not_modified += 1
            return cached["body"]
        if r.status_code in (404, 409, 422):  # missing, empty repo, bad compare ref
            body = None
        else:
            r.raise_for_status()
            body = r.text if raw else r.json()
        if cf and r.headers.get("etag"):
            cf.write_text(json.dumps({"etag": r.headers["etag"], "body": body}))
        return body

    # --- endpoints used by the collector ---

    def repo(self, full: str):
        return self._get(f"/repos/{full}")

    def releases(self, full: str):
        return self._get(f"/repos/{full}/releases", {"per_page": 100}) or []

    def contents(self, full: str, path: str, ref: str | None = None):
        """Directory listing (list of names) or None."""
        body = self._get(f"/repos/{full}/contents/{quote(path)}", {"ref": ref} if ref else None)
        return [x["name"] for x in body] if isinstance(body, list) else None

    def file(self, full: str, path: str, ref: str | None = None) -> str | None:
        return self._get(f"/repos/{full}/contents/{quote(path)}", {"ref": ref} if ref else None, raw=True)

    def last_commit(self, full: str, ref: str | None = None, path: str | None = None):
        params = {"per_page": 1}
        if ref:
            params["sha"] = ref
        if path:
            params["path"] = path
        body = self._get(f"/repos/{full}/commits", params)
        if not body:
            return None
        c = body[0]
        return {"sha": c["sha"][:8], "date": c["commit"]["committer"]["date"],
                "message": c["commit"]["message"].splitlines()[0][:120], "url": c["html_url"]}

    def commits(self, full: str, ref: str | None = None, path: str | None = None, n: int = 100) -> list[dict]:
        """The newest n commits on ref (touching path, if given), newest first."""
        params = {"per_page": n}
        if ref:
            params["sha"] = ref
        if path:
            params["path"] = path
        return [{"sha": c["sha"][:8], "date": c["commit"]["committer"]["date"],
                 "message": c["commit"]["message"].splitlines()[0][:120], "url": c["html_url"]}
                for c in self._get(f"/repos/{full}/commits", params) or []]

    def ahead_by(self, full: str, base: str, head: str) -> int | None:
        body = self._get(f"/repos/{full}/compare/{quote(base)}...{quote(head)}", {"per_page": 1})
        return body.get("ahead_by") if body else None

    def latest_run(self, full: str, branch: str):
        body = self._get(f"/repos/{full}/actions/runs", {"branch": branch, "per_page": 1, "status": "completed"})
        runs = (body or {}).get("workflow_runs") or []
        if not runs:
            return None
        r = runs[0]
        return {"name": r["name"], "conclusion": r["conclusion"], "date": r["updated_at"], "url": r["html_url"]}

    def org_repos(self, org: str) -> list[dict]:
        out, page = [], 1
        while True:
            body = self._get(f"/orgs/{org}/repos", {"per_page": 100, "page": page, "type": "public"}) or []
            out += body
            if len(body) < 100:
                return out
            page += 1
