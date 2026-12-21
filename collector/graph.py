"""Release order and before/after plans over the dependency graph.

Edges point from upstream to downstream. Only purl/release edges order releases: a
branch edge means "merge to the branch first", and the downstream picks the change up
on its next build, whatever the upstream's release state.
"""

from __future__ import annotations

from collections import defaultdict, deque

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


def plan(node: str, edges: list[dict], full: bool) -> dict[str, list[dict]]:
    """What to release/merge before `node` and what to refresh after it.

    Direct neighbours via any pin. With full=True:
      before: the walk continues past upstreams reached through a release-pinned
        edge (that upstream must itself be released, so its inputs matter); a
        branch edge stops it, since only the merge is needed.
      after: the walk follows every edge, since each downstream that takes the
        change passes it on to its own downstreams.
    """

    def walk(start: str, forward: bool) -> list[dict]:
        nbrs = defaultdict(list)
        for e in edges:
            a, b = (e["from"], e["to"]) if forward else (e["to"], e["from"])
            if a != b:
                nbrs[a].append((b, e["pin"]))
        seen: dict[str, dict] = {}
        q = deque([(start, 0)])
        while q:
            v, d = q.popleft()
            for w, pin in sorted(nbrs[v]):
                if w == start or w in seen:
                    continue
                seen[w] = {"id": w, "depth": d + 1, "via": v, "pin": pin}
                if full and (forward or pin in RELEASE_PINS):
                    q.append((w, d + 1))
        return sorted(seen.values(), key=lambda x: (x["depth"], x["id"]))

    return {"before": walk(node, forward=False), "after": walk(node, forward=True)}
