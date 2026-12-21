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
  value: new URLSearchParams(location.search).get("depth") === "full" ? "full" : "direct",
  format: (x) => (x === "direct" ? "direct dependencies" : "full chain")
}));
const onlyPlan = view(Inputs.toggle({label: "Only edges on the plan", value: false}));
```

```js
const plan = focus ? data.plans[focus][depth] : {before: [], after: []};
const beforeIds = new Set(plan.before.map((x) => x.id));
const afterIds = new Set(plan.after.map((x) => x.id));
const planOf = new Map([...plan.before.map((x) => [x.id, {...x, dir: "before"}]), ...plan.after.map((x) => [x.id, {...x, dir: "after"}])]);
const maxBefore = d3.max(plan.before, (x) => x.depth) ?? 0;
// step numbers in the order to act: before-steps count up to the selected repo, after-steps on from it
const stepOf = (x) => (x.dir === "before" ? maxBefore - x.depth + 1 : maxBefore + 1 + x.depth);
// edges on the plan: before -> via (towards focus), via -> after
const hot = new Set([
  ...plan.before.map((x) => `${x.id}>${x.via}`),
  ...plan.after.map((x) => `${x.via}>${x.id}`)
]);

const q = (s) => `"${String(s).replace(/"/g, '\\"')}"`;
function nodeAttrs(r) {
  const s = STATUS[r.status] ?? STATUS["not accessible"];
  const x = planOf.get(r.id);
  let fill = s.bg;
  if (r.id === focus) fill = "#ffe066";
  else if (x?.group === "check") fill = "#f8f9fa";
  else if (x?.dir === "before") fill = "#d0ebff";
  else if (x?.dir === "after") fill = "#e5dbff";
  const faded = focus && r.id !== focus && !x;
  const tag = r.artefact && r.latest_release ? `json ${r.latest_release.tag}` : r.latest_release?.tag ?? "no release";
  const step = r.id === focus ? `step ${maxBefore + 1}` : x ? (x.group === "check" ? "check" : `step ${stepOf(x)}`) : null;
  return [
    `label=${q(`${r.label}\n${tag}${step ? `\n${step}` : ""}`)}`,
    `style=${q(x?.group === "check" ? "filled,rounded,dashed" : "filled,rounded")}`,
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
  const kind = es.some((e) => e.kind === "content") ? "content" : "import";
  return {key, from: es[0].from, to: es[0].to, pin, kind, stale: es.some((e) => e.stale), edges: es};
});
function edgeAttrs(p) {
  const isHot = hot.has(p.key);
  const faded = focus && !isHot;
  const base = p.stale ? "#e03131" : "#495057";
  const lines = p.edges.flatMap((e) => e.links.map((l) =>
    `${l.kind === "content" ? "content" : "terms"}, ${PIN[e.pin]?.label ?? e.pin}: ${l.path ?? "?"} → ${(l.file ?? l.lands ?? "(build time)").replace("src/ontology/", "")}${l.stale ? " [stale]" : ""}`));
  return [
    `style=${PIN[p.pin]?.style ?? "solid"}`,
    `color=${q(faded ? base + "30" : base)}`,
    `penwidth=${isHot ? 2.5 : p.kind === "content" ? 1.4 : 0.9}`,
    // filled arrowhead: content merged in as is; open arrowhead: an import of terms
    `arrowhead=${p.kind === "content" ? "normal" : "empty"}`,
    `arrowsize=0.75`,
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
Columns follow the release order below, left to right. Arrowhead: <b>filled</b> = <i>content</i> (a component, bridge or taxonomy file merged in as is), <b>hollow</b> = <i>import</i> of the terms the repo uses. Line: <b>solid</b> = PURL or latest-release asset (a <i>release</i> is needed), <b>dashed</b> = only files from a branch head (a <i>merge</i> is enough), <b>dotted</b> = pinned version. <span style="color:#e03131">Red</span> = at least one stale link. Node border = status. Selected repo in yellow with its step number; <span style="background:#d0ebff">before</span> it in blue, <span style="background:#e5dbff">after</span> it in purple, dashed grey = <i>check</i>. Hover an edge for the files it carries; click a node for details.
</p>

```js
const via = (x) => html`${x.path.map((id, i) => html`${i ? " → " : ""}${i === x.path.length - 1 ? html`<b>${byId.get(id).label}</b>` : byId.get(id).label}`)}`;
const files = (x) => html`<code style="font-size:11px">${x.files.join(", ")}</code>`;
function stepText(x, dir) {
  const other = byId.get(x.id).label, v = byId.get(x.via).label;
  const p = x.pin, content = x.kind === "content";
  const json = (r) => html`<code>${r.artefact.file}</code>`;
  if (dir === "before" && byId.get(x.id).artefact) {
    return html`Update <b>${other}</b>'s ${json(byId.get(x.id))} (its export workflow regenerates the JSON and RDF from the curation tables). ${v} takes the file from the branch head, so no release is needed.`;
  }
  if (dir === "after" && byId.get(x.via).artefact && x.group !== "check") {
    return html`<b>${other}</b> is built from ${v}'s ${json(byId.get(x.via))}, after ${v} updates it. Refresh its copy (<code>make</code> in <code>src/dendrograms</code> regenerates the templates), rebuild and release it.`;
  }
  if (dir === "before") {
    if (p === "pinned") return html`${v} pins a version of ${other}. Bump the pin to take a newer one.`;
    const act = p === "branch" ? html`Merge the change to <b>${other}</b>'s branch` : html`Release <b>${other}</b>`;
    const how = content
      ? `${v} merges ${other}'s file in as is`
      : `${v} imports the ${other} terms it uses`;
    const when = p === "branch" ? "from the branch head, so no release is needed" : "from its latest release";
    return html`${act}. ${how}, ${when}.`;
  }
  if (x.group === "check") return html`<b>${other}</b> imports ${v}'s terms. Refresh its imports and release only if it uses terms that changed.`;
  if (p === "pinned") return html`<b>${other}</b> pins a version of ${v}. Bump the pin if it needs the change.`;
  const when = p === "branch" ? `on its next build after ${v} merges` : `after ${v} releases`;
  return content
    ? html`<b>${other}</b> merges ${v}'s file in as is, ${when}. Rebuild and release it.`
    : html`<b>${other}</b> imports ${v}'s terms, ${when}. Refresh its imports and release it.`;
}
function stepsTable(list, dir) {
  if (!list.length) return html`<p class="muted">Nothing.</p>`;
  const ordered = dir === "before" ? [...list].sort((a, b) => b.depth - a.depth || a.id.localeCompare(b.id)) : list;
  return html`<table>
    <thead><tr><th>Step</th><th>Repo</th><th>Status</th><th>Link</th><th>Path</th><th>Files</th><th>What to do</th></tr></thead>
    <tbody>${ordered.map((x) => html`<tr>
      <td>${stepOf({...x, dir})}</td>
      <td>${repoLink(byId.get(x.id))}</td>
      <td>${badge(byId.get(x.id).status)}</td>
      <td>${pinBadge(x.pin)}<br><span class="muted" style="font-size:11px">${x.kind === "content" ? "content" : "terms"}</span></td>
      <td style="font-size:12px">${dir === "before" ? html`${[...x.path].reverse().map((id, i, a) => html`${i ? " → " : ""}${id === x.id ? html`<b>${byId.get(id).label}</b>` : byId.get(id).label}`)}` : via(x)}</td>
      <td>${files(x)}</td>
      <td>${stepText(x, dir)}</td>
    </tr>`)}</tbody></table>`;
}
```

```js
const afterDo = plan.after.filter((x) => x.group === "do");
const afterCheck = plan.after.filter((x) => x.group === "check");
display(focus ? html`
<h2>Before ${byId.get(focus).artefact ? html`updating ${byId.get(focus).label}'s <code>${byId.get(focus).artefact.file}</code>` : `releasing ${byId.get(focus).label}`}</h2>
${stepsTable(plan.before, "before")}
<h2>After ${byId.get(focus).artefact ? html`updating ${byId.get(focus).label}'s <code>${byId.get(focus).artefact.file}</code>` : `releasing ${byId.get(focus).label}`}</h2>
${stepsTable(afterDo, "after")}
${afterCheck.length ? html`<h3>Check: only if they use the changed terms</h3>
<p class="muted">These repos import terms from a repo that takes in ${byId.get(focus).label}'s change. An import is a slice: they need a refresh only if the terms they use changed. The chain stops here.</p>
${stepsTable(afterCheck, "after")}` : ""}
${depth === "direct"
  ? html`<p class="muted"><b>Direct dependencies</b>: only the repos that use ${byId.get(focus).label}'s files themselves, or whose files it uses. Choose "full chain" to follow the change further.</p>`
  : html`<p class="muted"><b>Full chain</b> follows the change only where it actually travels. Through <i>content</i> links (components, bridges, taxonomy files merged in as is), a change reaches the next repo's outputs, so the chain goes on. An <i>import</i> takes only the terms a repo uses, so the chain stops there: the first step lists importers as normal; further on they are listed under <i>check</i>. Before-chains leave out upstreams' own imports. A file a repo serves straight back under the same name (Uberon's atlas bridges) carries the change only to that file's users.</p>`}
` : html`<p class="muted">Pick a repo to see its release plan.</p>`);
```

## Release order

Repos in the same step can be released in parallel. Only PURL and latest-release links set the order; a branch link only needs a merge. When an upstream in an earlier step releases, everything after it should refresh.

```js
display(html`<ol start="1">${data.layers.map((layer) => html`<li>${layer.map((id, i) => html`${i ? ", " : ""}${repoLink(byId.get(id))}`)}</li>`)}</ol>`);
```

```js
if (data.cycles.length) display(html`<div class="warning" label="Release cycles">
${data.cycles.map((c) => html`<p><b>${c.map((id) => byId.get(id).label).join(" ⇄ ")}</b>: each imports the other's release, so they share a step. A release of one leaves the other's import stale until its next release.</p>`)}
</div>`);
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
