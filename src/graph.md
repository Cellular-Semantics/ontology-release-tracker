---
title: Dependencies & release order
---

```js
import {STATUS, PIN, badge, pinBadge, day, repoLink, staleReason} from "./components/util.js";
const data = FileAttachment("data/tracker.json").json();
```

# Dependencies & release order

Arrows point from the upstream to the repo that uses it. Pick a repo to see what has to be released or merged before it, and what has to be refreshed after it.

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const initial = new URLSearchParams(location.search).get("id");
const focus = view(Inputs.select([null, ...data.repos.map((r) => r.id)], {
  label: "Repo",
  format: (id) => (id ? `${byId.get(id).label} (${byId.get(id).repo})` : "(none)"),
  value: byId.has(initial) ? initial : "wmbo"
}));
const depth = view(Inputs.radio(["direct", "full"], {
  label: "Show",
  value: "direct",
  format: (x) => (x === "direct" ? "direct dependencies" : "full chain")
}));
const onlyPlan = view(Inputs.toggle({label: "Only edges on the plan", value: false}));
```

```js
const plan = focus ? data.plans[focus][depth] : {before: [], after: []};
const beforeIds = new Set(plan.before.map((x) => x.id));
const afterIds = new Set(plan.after.map((x) => x.id));
// edges on the plan: before -> via (towards focus), via -> after
const hot = new Set([
  ...plan.before.map((x) => `${x.id}>${x.via}`),
  ...plan.after.map((x) => `${x.via}>${x.id}`)
]);

const q = (s) => `"${String(s).replace(/"/g, '\\"')}"`;
function nodeAttrs(r) {
  const s = STATUS[r.status] ?? STATUS["not accessible"];
  let fill = s.bg;
  if (r.id === focus) fill = "#ffe066";
  else if (beforeIds.has(r.id)) fill = "#d0ebff";
  else if (afterIds.has(r.id)) fill = "#e5dbff";
  const faded = focus && r.id !== focus && !beforeIds.has(r.id) && !afterIds.has(r.id);
  const tag = r.latest_release?.tag ?? (r.kind === "taxonomy" ? "branch head" : "no release");
  return [
    `label=${q(`${r.label}\n${tag}`)}`,
    `fillcolor=${q(fill)}`,
    `color=${q(faded ? "#ced4da" : s.color)}`,
    `fontcolor=${q(faded ? "#adb5bd" : "#212529")}`,
    `penwidth=${r.id === focus ? 3 : 1.5}`,
    `URL=${q(`./repo?id=${r.id}`)}`,
    `tooltip=${q(`${r.repo}\n${r.status}`)}`,
    r.kind === "taxonomy" ? `shape=note` : `shape=box`
  ].join(", ");
}
// One drawn edge per pair of repos. It is solid if any link between them needs a
// release (PURL / latest release), dashed if they are all branch links.
const RANK = {purl: 0, release: 1, branch: 2, pinned: 3};
const pairs = d3.groups(data.edges, (e) => `${e.from}>${e.to}`).map(([key, es]) => {
  const pin = es.map((e) => e.pin).sort((a, b) => RANK[a] - RANK[b])[0];
  return {key, from: es[0].from, to: es[0].to, pin, stale: es.some((e) => e.stale), edges: es};
});
function edgeAttrs(p) {
  const isHot = hot.has(p.key);
  const faded = focus && !isHot;
  const base = p.stale ? "#e03131" : "#495057";
  const lines = p.edges.flatMap((e) => e.links.map((l) =>
    `${PIN[e.pin]?.label ?? e.pin}: ${l.path ?? "?"} → ${l.file?.replace("src/ontology/", "") ?? "(build time)"}${l.stale ? " [stale]" : ""}`));
  return [
    `style=${PIN[p.pin]?.style ?? "solid"}`,
    `color=${q(faded ? base + "30" : base)}`,
    `penwidth=${isHot ? 2.5 : 1.2}`,
    `arrowsize=0.7`,
    // only release links order the layout; branch links would tangle it
    `constraint=${p.pin === "purl" || p.pin === "release"}`,
    `tooltip=${q(`${byId.get(p.from).label} → ${byId.get(p.to).label}\n${lines.join("\n")}`)}`
  ].join(", ");
}
const shown = focus && onlyPlan ? pairs.filter((p) => hot.has(p.key)) : pairs;
const src = `digraph {
  rankdir=LR; newrank=true; nodesep=0.3; ranksep=1.1; bgcolor="transparent";
  node [style="filled,rounded", fontname="sans-serif", fontsize=11, margin="0.12,0.05"];
  ${data.repos.map((r) => `${q(r.id)} [${nodeAttrs(r)}];`).join("\n  ")}
  ${data.layers.map((layer) => `{ rank=same; ${layer.map(q).join("; ")}; }`).join("\n  ")}
  ${shown.map((p) => `${q(p.from)} -> ${q(p.to)} [${edgeAttrs(p)}];`).join("\n  ")}
}`;
```

<div class="card" style="overflow:auto">${dot`${src}`}</div>

<p class="muted" style="font-size:13px">
Columns follow the release order below, left to right. Edges: <b>solid</b> = PURL import or latest-release asset (a <i>release</i> is needed), <b>dashed</b> = only files from a branch head (only a <i>merge</i> is needed), <b>dotted</b> = pinned version. <span style="color:#e03131">Red</span> = at least one stale link. Node border = status. Selected repo in yellow, things to do <span style="background:#d0ebff">before</span> it in blue, things to do <span style="background:#e5dbff">after</span> it in purple. Hover an edge for the files it carries; click a node for details.
</p>

```js
function stepText(x, dir) {
  const other = byId.get(x.id), via = byId.get(x.via);
  const p = x.pin;
  if (dir === "before") {
    if (p === "branch") return html`Merge the change to <b>${other.label}</b>'s branch. ${via.label} pulls the file from the branch head, so no release is needed.`;
    if (p === "pinned") return html`${via.label} uses a pinned version of ${other.label}. Bump the pin by hand if you need the new one.`;
    return html`Release <b>${other.label}</b>. ${via.label} ${p === "purl" ? "imports it by PURL" : "downloads its latest release asset"}, so it gets the new version only after the release.`;
  }
  if (p === "branch") return html`<b>${other.label}</b> pulls ${via.label}'s file from the branch head. It picks up the change on its next build after ${via.label} merges; rebuild and release it.`;
  if (p === "pinned") return html`<b>${other.label}</b> uses a pinned version of ${via.label}. Bump the pin by hand.`;
  return html`<b>${other.label}</b> ${p === "purl" ? "imports" : "downloads"} ${via.label}'s release. After ${via.label} releases, refresh its imports or components and release it.`;
}
function stepsTable(list, dir) {
  if (!list.length) return html`<p class="muted">Nothing.</p>`;
  const ordered = dir === "before" ? [...list].sort((a, b) => b.depth - a.depth || a.id.localeCompare(b.id)) : list;
  return html`<table>
    <thead><tr><th>Step</th><th>Repo</th><th>Status</th><th>Link</th><th>What to do</th></tr></thead>
    <tbody>${ordered.map((x) => html`<tr>
      <td>${dir === "before" ? ordered[0].depth - x.depth + 1 : x.depth}</td>
      <td>${repoLink(byId.get(x.id))}</td>
      <td>${badge(byId.get(x.id).status)}</td>
      <td>${pinBadge(x.pin)}</td>
      <td>${stepText(x, dir)}</td>
    </tr>`)}</tbody></table>`;
}
```

```js
display(focus ? html`
<h2>Before releasing ${byId.get(focus).label}</h2>
${stepsTable(plan.before, "before")}
<h2>After releasing ${byId.get(focus).label}</h2>
${stepsTable(plan.after, "after")}
${depth === "direct" ? html`<p class="muted">Showing direct dependencies only. Choose "full chain" to follow them further.</p>` : html`<p class="muted">Full chain: upstreams are followed past each one that must be <i>released</i> (its own inputs then matter too) and stop at branch dependencies. Downstreams are followed through every link.</p>`}
` : html`<p class="muted">Pick a repo to see its release plan.</p>`);
```

## Release order

Repos in the same step can be released in parallel. Only PURL and latest-release links set the order; a branch link only needs a merge. When an upstream in an earlier step releases, everything after it should refresh.

```js
display(html`<ol start="1">${data.layers.map((layer) => html`<li>${layer.map((id, i) => html`${i ? ", " : ""}${repoLink(byId.get(id))}`)}</li>`)}</ol>`);
```

```js
display(data.cycles.length ? html`<div class="warning" label="Release cycles">
${data.cycles.map((c) => html`<p><b>${c.map((id) => byId.get(id).label).join(" ⇄ ")}</b>: each imports the other's release, so they share a step. A release of one leaves the other's import stale until its next release.</p>`)}
</div>` : "");
```

## Stale links

```js
// one row per dependency; when several files are stale, explain with the newest change
const staleLinks = data.edges.filter((e) => e.stale).map((e) => {
  const ls = e.links.filter((l) => l.stale).sort((a, b) => d3.descending(a.upstream_changed, b.upstream_changed));
  return {
    from: byId.get(e.from),
    to: byId.get(e.to),
    pin: e.pin,
    files: ls,
    why: staleReason(ls[0], byId.get(e.from), byId.get(e.to))
  };
});
const wrap = (x) => html`<div style="white-space:normal">${x}</div>`;
display(Inputs.table(staleLinks, {
  columns: ["from", "to", "pin", "files", "why"],
  header: {from: "Upstream", to: "Downstream", pin: "Link", files: "Stale files", why: "Why"},
  format: {
    from: repoLink,
    to: repoLink,
    pin: pinBadge,
    files: (ls) => wrap(html`${ls.map((l, i) => html`${i ? html`<br>` : ""}<code style="font-size:11px">${(l.file ?? l.path ?? "?").replace("src/ontology/", "")}</code>`)}`),
    why: wrap
  },
  width: {from: 90, to: 90, pin: 90, files: 260},
  sort: "to",
  layout: "auto",
  rows: 20,
  select: false
}));
```
