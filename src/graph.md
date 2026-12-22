---
title: Release plan
---

```js
import {STATUS, PIN, statusChip, pinChip, repoLink, repoChip, day, staleReason, segmented, select, checkbox, table, observeTheme, tokens} from "./components/ui.js";
const data = FileAttachment("data/tracker.json").json();
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const params = new URLSearchParams(location.search);
const theme = Generators.observe(observeTheme);
```

# Release plan

<p class="lede">Pick a repo to see what has to be released or merged before it, and what has to be refreshed after it. Arrows point from the upstream to the repo that uses it.</p>

```js
const focusInput = select(data.repos.map((r) => r.id), {
  label: "Repo",
  value: byId.has(params.get("id")) ? params.get("id") : "wmbo",
  format: (id) => `${byId.get(id).label}  ·  ${byId.get(id).repo}`
});
const depthInput = segmented([["direct", "Direct dependencies"], ["full", "Full chain"]], {
  label: "Show",
  value: params.get("depth") === "full" ? "full" : "direct"
});
const onlyPlanInput = checkbox("Only edges on the plan", {value: false});
const showStaleInput = checkbox("Show stale links in red", {value: false});
display(html`<div class="toolbar">${focusInput}${depthInput}<div class="field"><span class="lbl">Graph</span><div class="checks">${onlyPlanInput}${showStaleInput}</div></div></div>`);
```

```js
const focus = Generators.input(focusInput);
const depth = Generators.input(depthInput);
const onlyPlan = Generators.input(onlyPlanInput);
const showStale = Generators.input(showStaleInput);
```

```js
// keep the URL shareable
history.replaceState(null, "", `?id=${encodeURIComponent(focus)}${depth === "full" ? "&depth=full" : ""}`);
```

<p class="help">${depth === "direct"
  ? html`<b>Direct dependencies</b>: only the repos that use ${byId.get(focus).label}'s files themselves, or whose files it uses.`
  : html`<b>Full chain</b>: follows the change only where it actually travels: on through <i>content</i> links (components, bridges, taxonomy files merged in as is); not past <i>imports</i>, which take only the terms a repo uses. Importers further down the chain are listed under <i>check</i>.`}</p>

```js
const plan = data.plans[focus][depth];
const maxBefore = d3.max(plan.before, (x) => x.depth) ?? 0;
const stepOf = (x, dir) => (dir === "before" ? maxBefore - x.depth + 1 : maxBefore + 1 + x.depth);
const planOf = new Map([
  ...plan.before.map((x) => [x.id, {...x, dir: "before", step: stepOf(x, "before")}]),
  ...plan.after.map((x) => [x.id, {...x, dir: "after", step: stepOf(x, "after")}])
]);
const hot = new Set([...plan.before.map((x) => `${x.id}>${x.via}`), ...plan.after.map((x) => `${x.via}>${x.id}`)]);
```

```js
theme; // redraw on theme change
const T = tokens();
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const q = (s) => `"${String(s).replace(/"/g, '\\"')}"`;

function nodeAttrs(r) {
  const x = planOf.get(r.id);
  const self = r.id === focus;
  const s = STATUS[r.status] ?? STATUS["not accessible"];
  const statusColor = T[s.c.slice(2)];
  const faded = !self && !x;
  let fill = T.surface, ink = T.ink, sub = T["ink-2"], border = T.rule, stepInk = T["ink-2"];
  if (self) [fill, ink, sub, border, stepInk] = [T["selected-fill"], T["selected-ink"], T["selected-ink"], T["selected-fill"], T["selected-ink"]];
  else if (x?.group === "check") [border, stepInk] = [T["after-ink"], T["after-ink"]];
  else if (x?.dir === "before") [fill, border, stepInk] = [T["before-fill"], T["before-ink"], T["before-ink"]];
  else if (x?.dir === "after") [fill, border, stepInk] = [T["after-fill"], T["after-ink"], T["after-ink"]];
  else if (faded) [ink, sub, border] = [T["ink-3"], T["ink-3"], T.hairline];
  const tag = r.artefact && r.latest_release ? `json ${r.latest_release.tag}` : r.latest_release?.tag ?? "no release";
  const step = self ? `STEP ${maxBefore + 1} · THIS REPO` : x ? (x.group === "check" ? "CHECK" : `STEP ${x.step}`) : null;
  const label = `<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="1">
    <TR><TD><FONT POINT-SIZE="12.5" COLOR="${ink}"><B>${esc(r.label)}</B></FONT></TD></TR>
    <TR><TD><FONT POINT-SIZE="9.5" COLOR="${faded ? sub : statusColor}">${s.icon}</FONT><FONT POINT-SIZE="9.5" COLOR="${sub}"> ${esc(tag)}</FONT></TD></TR>
    ${step ? `<TR><TD><FONT POINT-SIZE="8.5" COLOR="${stepInk}"><B>${step}</B></FONT></TD></TR>` : ""}
  </TABLE>>`;
  return [
    `label=${label}`,
    `shape=${r.kind === "taxonomy" ? "note" : "box"}`,
    `style=${q(`filled,rounded${x?.group === "check" ? ",dashed" : ""}`)}`,
    `fillcolor=${q(fill)}`,
    `color=${q(border)}`,
    `penwidth=${self || x ? 1.6 : 1}`,
    `URL=${q(`./repo?id=${r.id}`)}`,
    `tooltip=${q(`${r.label} (${r.repo})\n${r.status}`)}`
  ].join(", ");
}

// one drawn edge per pair of repos; solid if any link between them needs a release
const RANK = {purl: 0, release: 1, branch: 2, pinned: 3};
const STYLE = {purl: "solid", release: "solid", branch: "dashed", pinned: "dotted"};
const pairs = d3.groups(data.edges, (e) => `${e.from}>${e.to}`).map(([key, es]) => ({
  key, from: es[0].from, to: es[0].to, edges: es,
  pin: es.map((e) => e.pin).sort((a, b) => RANK[a] - RANK[b])[0],
  kind: es.some((e) => e.kind === "content") ? "content" : "import",
  stale: es.some((e) => e.stale)
}));
function edgeAttrs(p) {
  const isHot = hot.has(p.key);
  let color = isHot ? T.ink : T["ink-3"];
  if (!isHot && focus) color = T.hairline;
  if (showStale && p.stale) color = T.critical;
  const lines = p.edges.flatMap((e) => e.links.map((l) =>
    `${l.kind === "content" ? "content" : "terms"}, ${PIN[e.pin]?.label ?? e.pin}: ${(l.path ?? "?").split("/").pop()}${l.stale ? "  [stale]" : ""}`));
  return [
    `style=${STYLE[p.pin] ?? "solid"}`,
    `color=${q(color)}`,
    `penwidth=${isHot ? 2.2 : showStale && p.stale ? 1.6 : 1}`,
    `arrowhead=${p.kind === "content" ? "normal" : "empty"}`,
    `arrowsize=0.8`,
    `constraint=${p.pin === "purl" || p.pin === "release"}`,
    `tooltip=${q(`${byId.get(p.from).label} → ${byId.get(p.to).label}\n${lines.join("\n")}`)}`
  ].join(", ");
}
const shown = onlyPlan ? pairs.filter((p) => hot.has(p.key)) : pairs;
const src = `digraph {
  rankdir=LR; newrank=true; nodesep=0.28; ranksep=1.0; bgcolor="transparent"; pad=0.2;
  ratio=fill; size="15,8.5!";
  node [fontname="Helvetica,Arial,sans-serif", margin="0.14,0.06"];
  ${data.repos.map((r) => `${q(r.id)} [${nodeAttrs(r)}];`).join("\n  ")}
  ${data.layers.map((layer) => `{ rank=same; ${layer.map(q).join("; ")}; }`).join("\n  ")}
  ${shown.map((p) => `${q(p.from)} -> ${q(p.to)} [${edgeAttrs(p)}];`).join("\n  ")}
}`;
```

```js
theme;
const L = tokens();
const line = (dash, head) => html`<svg width="34" height="10" aria-hidden="true"><line x1="1" y1="5" x2="25" y2="5" stroke="${L.ink}" stroke-width="1.6" stroke-dasharray="${dash || "none"}"></line>${head === "filled"
  ? html`<path d="M24 1 L33 5 L24 9 Z" fill="${L.ink}"></path>`
  : html`<path d="M24 1.5 L32.5 5 L24 8.5 Z" fill="${L.surface}" stroke="${L.ink}" stroke-width="1.2"></path>`}</svg>`;
display(html`<div class="card graph-card">
  ${dot`${src}`}
  <div class="legend">
    <span class="lh">Arrowhead</span>
    <span class="k">${line("", "filled")} content merged in as is</span>
    <span class="k">${line("", "hollow")} import of the terms used</span>
    <span class="lh">Line</span>
    <span class="k">${line("", "filled")} needs a <b>release</b></span>
    <span class="k">${line("5 3", "filled")} a <b>merge</b> is enough</span>
    <span class="k">${line("1.5 3", "filled")} pinned version</span>
  </div>
  <div class="legend">
    <span class="lh">Node</span>
    <span class="k"><span class="sw" style="background: var(--selected-fill); border-color: var(--selected-fill)"></span> selected repo</span>
    <span class="k"><span class="sw" style="background: var(--before-fill); border-color: var(--before-ink)"></span> before it</span>
    <span class="k"><span class="sw" style="background: var(--after-fill); border-color: var(--after-ink)"></span> after it</span>
    <span class="k"><span class="sw" style="border: 1.5px dashed var(--after-ink)"></span> check</span>
    <span class="k">${Object.entries(STATUS).filter(([k]) => k !== "not accessible").map(([k, s]) => html`<span class="k" style="margin-right:10px"><span style=${`color: var(${s.c})`}>${s.icon}</span> ${k}</span>`)}</span>
  </div>
</div>`);
```

```js
function action(x, dir) {
  const other = byId.get(x.id).label, v = byId.get(x.via).label;
  const content = x.kind === "content";
  const json = (r) => html`<code>${r.artefact.file}</code>`;
  if (dir === "before" && byId.get(x.id).artefact) {
    return html`Update <b>${other}</b>'s ${json(byId.get(x.id))} (its export workflow regenerates the JSON and RDF from the curation tables). ${v} takes it from the branch head, so no release is needed.`;
  }
  if (dir === "after" && byId.get(x.via).artefact && x.group !== "check") {
    return html`<b>${other}</b> is built from ${v}'s ${json(byId.get(x.via))}, after ${v} updates it. Refresh its copy (<code>make</code> in <code>src/dendrograms</code> regenerates the templates), rebuild and release it.`;
  }
  if (dir === "before") {
    if (x.pin === "pinned") return html`${v} pins a version of ${other}. Bump the pin to take a newer one.`;
    const act = x.pin === "branch" ? html`Merge the change to <b>${other}</b>'s branch` : html`Release <b>${other}</b>`;
    const how = content ? `${v} merges ${other}'s file in as is` : `${v} imports the ${other} terms it uses`;
    return html`${act}. ${how}, ${x.pin === "branch" ? "from the branch head, so no release is needed" : "from its latest release"}.`;
  }
  if (x.group === "check") return html`<b>${other}</b> imports ${v}'s terms. Refresh its imports and release only if it uses terms that changed.`;
  if (x.pin === "pinned") return html`<b>${other}</b> pins a version of ${v}. Bump the pin if it needs the change.`;
  const when = x.pin === "branch" ? `on its next build after ${v} merges` : `after ${v} releases`;
  return content
    ? html`<b>${other}</b> merges ${v}'s file in as is, ${when}. Rebuild and release it.`
    : html`<b>${other}</b> imports ${v}'s terms, ${when}. Refresh its imports and release it.`;
}
const pathText = (x, dir) => (dir === "before" ? [...x.path].reverse() : x.path).map((id) => byId.get(id).label).join(" → ");
function item(x, dir) {
  const r = byId.get(x.id);
  return html`<div class="item">
    <div class="row"><span class="name">${repoLink(r)}</span>${statusChip(r.status)}${pinChip(x.pin, x.kind)}</div>
    <p class="what">${action(x, dir)}</p>
    <div class="meta"><span>Path: ${pathText(x, dir)}</span><span>Files: <code>${x.files.join(", ")}</code></span></div>
  </div>`;
}
function stepLi(n, cls, title, items) {
  return html`<li class=${`step ${cls}`}><div class="num">${n}</div><div><div class="title">${title}</div>${items}</div></li>`;
}
const me = byId.get(focus);
const beforeSteps = d3.groups(plan.before, (x) => stepOf(x, "before")).sort((a, b) => a[0] - b[0]);
const afterDo = plan.after.filter((x) => x.group === "do");
const afterCheck = plan.after.filter((x) => x.group === "check");
const afterSteps = d3.groups(afterDo, (x) => stepOf(x, "after")).sort((a, b) => a[0] - b[0]);
display(html`<h2>Steps for ${me.label}</h2>
<ol class="steps">
  ${beforeSteps.map(([n, xs]) => stepLi(n, "before", n === maxBefore ? "Before: direct inputs" : "Before: inputs of the inputs", xs.map((x) => item(x, "before"))))}
  ${stepLi(maxBefore + 1, "self", "This repo", html`<div class="item"><div class="row"><span class="name">${me.label}</span>${statusChip(me.status)}</div>
    <p class="what">${me.artefact ? html`Update <b>${me.label}</b>'s <code>${me.artefact.file}</code> (the export workflow regenerates it from the curation tables)` : html`Release <b>${me.label}</b>`}${plan.before.length ? " once the steps above are done" : ""}.${me.stale_inputs?.length ? html` It has stale inputs from ${me.stale_inputs.map((id, i) => html`${i ? ", " : ""}${repoLink(byId.get(id))}`)}.` : ""}</p></div>`)}
  ${afterSteps.map(([n, xs]) => stepLi(n, "after", n === maxBefore + 2 ? "After: repos that use it" : "After: further down the chain", xs.map((x) => item(x, "after"))))}
  ${afterCheck.length ? stepLi("?", "after check", "Check: only if they use the changed terms", afterCheck.map((x) => item(x, "after"))) : ""}
</ol>
${!plan.after.length ? html`<p class="muted small">Nothing tracked here uses ${me.label}.</p>` : ""}`);
```

## Release order

<p class="small muted">Repos in the same step can be released in parallel. Only PURL and latest-release links set the order; a branch link only needs a merge.</p>

```js
display(html`<div class="order">${data.layers.map((layer, i) => html`<div class="col">
  <div class="h">Step ${i + 1}${i ? html`<span class="faint"> · after step ${i}</span>` : ""}</div>
  <div class="list">${layer.map((id) => repoChip(byId.get(id)))}</div>
</div>`)}</div>`);
```

```js
if (data.cycles.length) display(html`<div class="callout warn">${data.cycles.map((c) => html`<b>${c.map((id) => byId.get(id).label).join(" ⇄ ")}</b> import each other's releases, so they share a step. A release of one leaves the other's import stale until its next release.`)}</div>`);
```

## Stale links

```js
const staleRows = data.edges.filter((e) => e.stale).map((e) => {
  const ls = e.links.filter((l) => l.stale).sort((a, b) => d3.descending(a.upstream_changed, b.upstream_changed));
  return {from: byId.get(e.from), to: byId.get(e.to), pin: e.pin, kind: e.kind, links: ls, why: staleReason(ls[0], byId.get(e.from), byId.get(e.to))};
}).sort((a, b) => a.to.label.localeCompare(b.to.label) || a.from.label.localeCompare(b.from.label));
display(html`<div class="card" style="padding: 4px 8px">${table(staleRows, [
  {label: "Downstream", render: (r) => html`<b>${repoLink(r.to)}</b>`},
  {label: "Upstream", render: (r) => repoLink(r.from)},
  {label: "Link", render: (r) => pinChip(r.pin, r.kind)},
  {label: "Stale files", render: (r) => html`${r.links.map((l, i) => html`${i ? html`<br>` : ""}<code>${(l.file ?? l.path ?? "?").replace("src/ontology/", "").split("/").pop()}</code>`)}`},
  {label: "Why", render: (r) => html`<span class="small">${r.why}</span>`}
], {empty: "No stale links."})}</div>`);
```
