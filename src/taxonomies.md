---
title: Taxonomies
---

```js
import {age, day, repoLink, ghLink, ciChip, pinChip, staleReason, table, observeTheme, tokens} from "./components/ui.js";
const data = FileAttachment("data/tracker.json").json();
const theme = Generators.observe(observeTheme);
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const taxa = data.repos.filter((r) => r.kind === "taxonomy");
```

# Taxonomies

<p class="lede">The cell-type taxonomies the brain ontologies are built from. A taxonomy has no GitHub releases: its managed artefact is the <b>CAS JSON</b> in the repo root, which the export workflow regenerates from the curation tables and publishes under a PURL. The <code>.rdf</code> next to it is generated from the JSON. So a taxonomy's versions are the commits to its JSON, and anything an ontology takes from it, JSON or RDF, is dated by the JSON.</p>

```js
const none = html`<span class="faint">–</span>`;
display(html`<div class="card flush">${table(taxa, [
  {label: "Taxonomy", render: (r) => html`<b>${repoLink(r)}</b><span class="sub clip" title=${r.repo}>${r.repo}</span>`},
  {label: "Artefact", render: (r) => r.artefact
    ? html`${ghLink(r.artefact.url, html`<code class="path">${r.artefact.file}</code>`)}<span class="sub">${ghLink(r.artefact.purl, "PURL ↗")}</span>`
    : html`<span class="faint">no JSON in the root</span>`},
  {label: "Latest version", render: (r) => r.latest_release
    ? html`<b>${ghLink(r.latest_release.url, r.latest_release.tag)}</b><span class="sub">${day(r.latest_release.date)}, ${age(r.latest_release.date)}</span>`
    : none},
  {label: "Versions", num: true, render: (r) => r.release_count ?? 0},
  {label: "Typical gap", num: true, render: (r) => (r.cadence_days != null ? html`<span class="nowrap">${r.cadence_days} d</span>` : none)},
  {label: "Export", render: (r) => ciChip(r.ci)}
], {empty: "No taxonomies are tracked."})}</div>`);
```

## Used by

<p class="muted small">Every file an ontology takes from a taxonomy. <b>Current</b> means the ontology took it in after the taxonomy's latest JSON version: for the JSON, at the last commit to its copy in <code>src/dendrograms</code> (the templates are generated from it); for the RDF, which its Makefile fetches at build time, at its last release.</p>

```js
const usedBy = data.edges.filter((e) => byId.get(e.from)?.kind === "taxonomy").flatMap((e) => e.links.map((l) => ({
  tax: byId.get(e.from), ont: byId.get(e.to), l, why: staleReason(l, byId.get(e.from), byId.get(e.to))
}))).sort((a, b) => a.ont.label.localeCompare(b.ont.label) || (a.l.path ?? "").localeCompare(b.l.path ?? ""));
const code = (s) => html`<code class="path">${s}</code>`;
function state(x) {
  const s = x.l.stale;
  const [c, icon, text] = s == null ? ["--neutral", "?", "unknown"] : s ? ["--serious", "▲", "stale"] : ["--good", "✓", "current"];
  return html`<span class="chip" style=${`--c: var(${c})`}><span class="ico" aria-hidden="true">${icon}</span>${text}</span><span class="sub why">${x.why}</span>`;
}
display(html`<div class="card flush">${table(usedBy, [
  {label: "Ontology", render: (x) => html`<b>${repoLink(x.ont)}</b>`},
  {label: "From", render: (x) => repoLink(x.tax)},
  {label: "File", render: (x) => html`${ghLink(x.l.url, code(x.l.path))}<span class="sub">${pinChip(x.l.pin, x.l.kind)}</span>`},
  {label: "Lands in", render: (x) => code((x.l.file ?? x.l.lands ?? "").replace("src/ontology/", ""))},
  {label: "State", render: state}
], {empty: "No tracked ontology uses a taxonomy."})}</div>`);
```

<div class="callout">To take a new version: run <code>make</code> in the ontology's <code>src/dendrograms</code> (it downloads the JSON and regenerates the templates), commit, then rebuild and release the ontology. The RDF component is refreshed by that build.</div>

## Versions

<p class="muted small">Each dot is a commit to the taxonomy's CAS JSON. Hover for the commit message; click to open it.</p>

```js
theme; // redraw on theme change
const T = tokens();
const vs = taxa.flatMap((r) => (r.releases ?? []).map((x) => ({taxonomy: r.label, tag: x.tag, name: x.name, date: new Date(x.date), url: x.url})));
display(html`<div class="card">${Plot.plot({
  width: Math.min(width, 1200),
  height: 60 + 40 * taxa.length,
  marginLeft: 118,
  marginTop: 8,
  style: {fontFamily: "var(--font-ui)", fontSize: "12.5px", color: T["ink-2"], background: "transparent"},
  x: {label: null, grid: true},
  y: {label: null, domain: taxa.map((r) => r.label)},
  marks: [
    Plot.gridX({stroke: T.hairline, strokeOpacity: 1}),
    Plot.ruleY(taxa.map((r) => r.label), {stroke: T.hairline}),
    Plot.dot(vs, {x: "date", y: "taxonomy", fill: T["series-1"], stroke: T.surface, strokeWidth: 1.5, r: 5.5,
      channels: {Commit: "tag", Message: "name"}, tip: {format: {x: (d) => d.toISOString().slice(0, 10), y: true, Commit: true, Message: true}},
      href: "url", target: "_blank"}),
    Plot.ruleX([new Date()], {stroke: T["ink-3"], strokeDasharray: "3,3"})
  ]
})}</div>`);
```

```js
for (const r of taxa) {
  display(html`<details class="howto"><summary>${r.label}: ${r.release_count ?? 0} versions of <code>${r.artefact?.file ?? "?"}</code></summary><div>
  <div class="card flush">${table((r.releases ?? []).slice(0, 30), [
    {label: "Commit", render: (x) => html`<b>${ghLink(x.url, x.tag)}</b>`},
    {label: "Date", render: (x) => html`<span class="nowrap">${day(x.date)}</span><span class="sub">${age(x.date)}</span>`},
    {label: "Message", render: (x) => x.name}
  ])}</div></div></details>`);
}
```
