"""Release order and before/after plans over the dependency graph.

Edges point from upstream to downstream. Only purl/release edges order releases: a
branch edge means "merge to the branch first", and the downstream picks the change up
on its next build, whatever the upstream's release state.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath

RELEASE_PINS = {"purl", "release"}


def sccs(nodes: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Tarjan, iterative. Returns components in reverse topological order."""
    adj = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    i = 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, pi = work.pop()
            if pi == 0:
                index[v] = low[v] = i
                i += 1
                stack.append(v)
                on.add(v)
            recurse = False
            for j in range(pi, len(adj[v])):
                w = adj[v][j]
                if w not in index:
                    work.append((v, j + 1))
                    work.append((w, 0))
                    recurse = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if recurse:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                out.append(sorted(comp))
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
    return out


def release_layers(nodes: list[str], edges: list[dict]) -> tuple[list[list[str]], list[list[str]]]:
    """Layer 0 has no release-pinned upstream. Cycles collapse into one group.

    Returns (layers, cycles): layers is a list of node lists, cycles the groups of
    more than one node that must be released together (or iterated).
    """
    rel = sorted({(e["from"], e["to"]) for e in edges if e["pin"] in RELEASE_PINS and e["from"] != e["to"]})
    comps = sccs(nodes, rel)
    comp_of = {n: k for k, c in enumerate(comps) for n in c}
    preds = defaultdict(set)
    for a, b in rel:
        ca, cb = comp_of[a], comp_of[b]
        if ca != cb:
            preds[cb].add(ca)
    depth: dict[int, int] = {}
    # comps is reverse-topological: iterate reversed so predecessors come first
    for k in reversed(range(len(comps))):
        depth[k] = 1 + max((depth[p] for p in preds[k]), default=-1)
    layers: list[list[str]] = []
    for k, c in enumerate(comps):
        d = depth[k]
        while len(layers) <= d:
            layers.append([])
        layers[d].extend(c)
    return [sorted(layer) for layer in layers], [c for c in comps if len(c) > 1]


def _base(p: str | None) -> str | None:
    """File basename, minus the 'new-' prefix of freshly built bridge files, so
    new-uberon-bridge-to-mba.owl and uberon-bridge-to-mba.owl count as one file."""
    if not p:
        return None
    n = PurePosixPath(p).name
    return n[4:] if n.startswith("new-") else n


def plan(node: str, links: list[dict], full: bool) -> dict[str, list[dict]]:
    """What to release/merge before `node`, and what to refresh after it.

    `links` are file-level dependencies: from, to, pin, kind (content | import),
    path (the upstream file) and lands (the file it becomes in the downstream).

    direct: every repo linked to `node`, either way.

    full: the change is followed only where it actually travels.
      - Through *content* links (components, bridges, taxonomy files): the file
        is merged in as is, so its changes reach the downstream's outputs.
      - Not through *import* links: an import takes a slice of terms. After:
        a repo reached that way beyond the first step is listed as "check" (it
        matters only if it uses the changed terms) and the walk stops. Before:
        an upstream's own imports don't change what it passes on, so they are left out.
      - Pass-through files: a repo that serves a file under the same name it
        received (Uberon takes MBAO's new-uberon-bridge-to-mba.owl and serves
        uberon-bridge-to-mba.owl back to MBAO) passes the change on only through
        that file. Every other content input goes into the repo's build, and
        reaches all of its content outputs except pass-through ones.
    """
    ins, outs = defaultdict(list), defaultdict(list)
    for lk in links:
        if lk["from"] != lk["to"]:
            outs[lk["from"]].append(lk)
            ins[lk["to"]].append(lk)

    def through(d: str):
        """(passthrough in-links by basename, passthrough out-links by basename) of repo d."""
        out_names = {_base(lk["path"]) for lk in outs[d] if lk["kind"] == "content"} - {None}
        in_names = {_lands_base(lk) for lk in ins[d] if lk["kind"] == "content"} - {None}
        shared = out_names & _strip(in_names)
        p_in = [lk for lk in ins[d] if lk["kind"] == "content" and _strip({_lands_base(lk)}) & shared]
        p_out = [lk for lk in outs[d] if lk["kind"] == "content" and _base(lk["path"]) in shared]
        return p_in, p_out

    def next_links(v: str, arrived: list[dict] | None, forward: bool) -> list[tuple[dict, str]]:
        if arrived is None:  # the start: everything it touches directly
            return [(lk, "do") for lk in (outs[v] if forward else ins[v])]
        p_in, p_out = through(v)
        res: list[tuple[dict, str]] = []
        if forward:
            got = _strip({_lands_base(lk) for lk in arrived})
            # pass-through files go on under the same name
            res += [(lk, "do") for lk in p_out if _base(lk["path"]) in got]
            if any(lk not in p_in for lk in arrived):  # a build input: every built output
                res += [(lk, "do") for lk in outs[v] if lk["kind"] == "content" and lk not in p_out]
                res += [(lk, "check") for lk in outs[v] if lk["kind"] == "import"]
        else:
            need = {_base(lk["path"]) for lk in arrived}
            res += [(lk, "do") for lk in p_in if _strip({_lands_base(lk)}) & need]
            if any(lk not in p_out for lk in arrived):  # v builds it: its build inputs
                res += [(lk, "do") for lk in ins[v] if lk["kind"] == "content" and lk not in p_in]
        return res

    def walk(forward: bool) -> list[dict]:
        seen: dict[str, dict] = {}
        level = [(node, None, [node])]  # (repo, links the change arrived by, path)
        depth = 0
        while level:
            depth += 1
            found: dict[str, dict] = {}
            for v, arrived, path in level:
                for lk, group in next_links(v, arrived, forward):
                    w = lk["to"] if forward else lk["from"]
                    if w == node:
                        continue
                    prev = seen.get(w)
                    if prev and not (prev["group"] == "check" and group == "do"):
                        continue
                    cur = found.get(w)
                    if cur is None or (cur["group"] == "check" and group == "do"):
                        found[w] = {"id": w, "depth": depth, "via": v, "group": group,
                                    "path": path + [w], "links": [lk]}
                    elif cur["group"] == group and cur["via"] == v and lk not in cur["links"]:
                        cur["links"].append(lk)
            seen.update(found)
            if not full:
                break
            level = []
            for w, x in found.items():
                arrived = [lk for lk in x["links"] if lk["kind"] == "content"]
                if x["group"] == "do" and arrived:
                    level.append((w, arrived, x["path"]))
        res = []
        for x in sorted(seen.values(), key=lambda x: (x["depth"], x["group"] != "do", x["id"])):
            lks = x.pop("links")
            main = [lk for lk in lks if lk["kind"] == "content"] or lks  # describe by the content link
            pin = min((lk["pin"] for lk in main), key=lambda p: ("purl", "release", "branch", "pinned").index(p))
            res.append({**x, "kind": main[0]["kind"], "pin": pin,
                        "files": sorted({(lk["path"] or "?").split("/")[-1] for lk in main})})
        return res

    return {"before": walk(forward=False), "after": walk(forward=True)}


def _lands_base(lk: dict) -> str | None:
    return _base(lk.get("lands"))


def _strip(names: set) -> set:
    """Basenames, minus the 'new-' prefix of freshly built bridge files."""
    return {n[4:] if n and n.startswith("new-") else n for n in names} - {None}
