"""Read dependency URLs out of an ODK repo's config and custom Makefile.

Every dependency gets a kind, which says what flows along it:
  content  the upstream file is merged into the downstream as is (an ODK component,
           a Makefile download that feeds a component or template: comp files,
           bridges, taxonomy RDF). The upstream's own changes pass through, so the
           downstream's users get them too.
  import   the downstream takes a slice of the upstream's terms (an ODK import,
           a mirror, a mapping set). Only the terms it uses pass through.
"""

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
    name: str | None  # import id, component filename, or Makefile rule target / variable
    file: str | None  # repo path of the file it lands in, when known
    kind: str = "content"  # content | import


def parse_odk(text: str) -> list[RawDep]:
    d = yaml.safe_load(text) or {}
    out: list[RawDep] = []
    group = d.get("import_group") or {}
    # With base merging, ODK merges every import into one file; any per-import
    # *_import.owl still in the repo is a leftover and says nothing about freshness.
    merged = str(group.get("use_base_merging", "")).lower() in ("true", "yes", "1")
    for p in group.get("products") or []:
        iid = p.get("id")
        if not iid:
            continue
        url = p.get("mirror_from") or PURL.format(id=iid)
        lands = "merged_import.owl" if merged else f"{iid}_import.owl"
        out.append(RawDep(url, "import", iid, f"src/ontology/imports/{lands}", "import"))
    for p in ((d.get("components") or {}).get("products") or []):
        fn = p.get("filename")
        srcs = p.get("sources") or ([p["source"]] if p.get("source") else [])
        for s in srcs:
            if isinstance(s, str):
                out.append(RawDep(s, "component", fn, f"src/ontology/components/{fn}" if fn else None, "content"))
    return out


# --- Makefiles -------------------------------------------------------------------
#
# The custom Makefiles are often copied between repos and carry rules a repo never
# runs (e.g. every atlas ontology has download rules for every atlas's Uberon
# bridge, but `BRIDGES = dhba` means only its own is built). So variables are
# expanded and a URL counts only if it is used by a rule whose target is referenced
# somewhere else in the file (or cannot be checked, e.g. a phony name or a target
# under a directory variable defined by the ODK-generated Makefile).

_VAR = re.compile(r"\$[({]([A-Za-z_][A-Za-z0-9_]*)[)}]")
_PATSUBST = re.compile(r"\$\(patsubst\s+([^,()]+),\s*([^,()]+),\s*([^()]*)\)")
_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_.-]*)\s*(::=|:=|\?=|\+=|!=|=)\s*(.*)$")


def _logical_lines(text: str) -> list[str]:
    out, buf = [], ""
    for line in text.splitlines():
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        out.append(buf + line)
        buf = ""
    if buf:
        out.append(buf)
    return out


def _rule_split(line: str) -> tuple[str, str] | None:
    """'targets: prereqs' -> (targets, prereqs); the colon must be outside $(...)."""
    depth = 0
    for i, ch in enumerate(line):
        if ch in "({":
            depth += 1
        elif ch in ")}":
            depth -= 1
        elif ch == ":" and depth == 0:
            if line[i + 1:i + 2] == "=":
                return None
            rest = line[i + 1:].lstrip(":")
            return line[:i], rest
    return None


def _patsubst(m: re.Match) -> str:
    pat, rep, words = m.group(1).strip(), m.group(2).strip(), m.group(3).split()
    if pat.count("%") != 1:
        return m.group(0)
    pre, post = pat.split("%")
    out = []
    for w in words:
        if w.startswith(pre) and w.endswith(post) and len(w) >= len(pre) + len(post):
            stem = w[len(pre):len(w) - len(post)] if post else w[len(pre):]
            out.append(rep.replace("%", stem, 1))
        else:
            out.append(w)
    return " ".join(out)


def _expand(s: str, env: dict[str, str]) -> str:
    for _ in range(12):
        new = _PATSUBST.sub(_patsubst, s)
        new = _VAR.sub(lambda m: env.get(m.group(1), m.group(0)), new)
        if new == s:
            return s
        s = new
    return s


def _kind(target: str, url: str) -> str:
    t = target.lower()
    if url.endswith(".sssom.tsv") or "mirror" in t or "imports/" in t or "importdir" in t:
        return "import"
    return "content"


def parse_makefile(text: str) -> list[RawDep]:
    lines = [ln for ln in _logical_lines(text)]
    env: dict[str, str] = {}
    for ln in lines:
        if ln.startswith("\t") or ln.lstrip().startswith("#"):
            continue
        m = _ASSIGN.match(ln.strip())
        if m:
            name, op, val = m.group(1), m.group(2), re.sub(r"\s+#.*$", "", m.group(3)).strip()
            env[name] = (env.get(name, "") + " " + val).strip() if op == "+=" else val

    # walk the file: which rule is each line part of?
    entries = []  # (index, kind, rule_id, raw)
    rules: dict[int, list[str]] = {}  # rule_id -> targets
    rule_lines: dict[int, set[int]] = {}
    current = None
    for i, ln in enumerate(lines):
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        if ln.startswith("\t"):
            if current is not None:
                rule_lines[current].add(i)
            entries.append((i, "recipe", current, ln))
            continue
        s = ln.strip()
        if _ASSIGN.match(s):
            current = None
            entries.append((i, "assign", None, s))
            continue
        rs = _rule_split(s) if not s.startswith(("ifeq", "ifneq", "ifdef", "ifndef", "else", "endif", "include", "-include", "define", "endef", "export")) else None
        if rs:
            current = i
            rules[i] = _expand(rs[0], env).split()
            rule_lines[i] = {i}
            entries.append((i, "header", i, s))
        else:
            current = None
            entries.append((i, "other", None, s))

    expanded = {i: _expand(raw, env) for i, _, _, raw in entries}

    def target_live(rule_id: int) -> bool:
        own = rule_lines[rule_id]
        for t in rules[rule_id]:
            if "%" in t or "/" not in t or t.startswith("."):
                return True
            if any(t in txt for j, txt in expanded.items() if j not in own):
                return True
            if "$(" in t or "${" in t:
                return True
        return False

    live_cache: dict[int, bool] = {}
    out: list[RawDep] = []
    seen: set[str] = set()
    for i, kind, rule_id, _raw in entries:
        if kind not in ("recipe", "header") or rule_id is None:
            continue
        if rule_id not in live_cache:
            live_cache[rule_id] = target_live(rule_id)
        if not live_cache[rule_id]:
            continue
        target = " ".join(rules[rule_id])
        for url in _URL.findall(expanded[i]):
            url = url.rstrip(".:")
            if url in seen:
                continue
            seen.add(url)
            out.append(RawDep(url, "makefile", target, None, _kind(target, url)))
    return out


def parse_dendrogram_makefile(text: str, base: str = "src/dendrograms") -> list[RawDep]:
    """src/dendrograms/Makefile downloads the taxonomy (CAS JSON) that the pattern
    templates are generated from. The rule target is the committed copy, relative to
    the Makefile's own directory."""
    out = []
    for d in parse_makefile(text):
        t = (d.name or "").split()[0] if d.name else ""
        file = f"{base}/{t}" if t and "/" not in t and "%" not in t and "$" not in t else None
        out.append(RawDep(d.url, "dendrograms", d.name, file, "content"))
    return out


def dead_makefile_urls(text: str) -> list[str]:
    """URLs on non-comment lines that parse_makefile ignores (unused rules or variables)."""
    used = {d.url for d in parse_makefile(text)}
    allurls = set()
    for ln in _logical_lines(text):
        if ln.lstrip().startswith("#"):
            continue
        allurls.update(u.rstrip(".:") for u in _URL.findall(ln))
    return sorted(u for u in allurls - used if "github" in u or "purl.obolibrary" in u)
