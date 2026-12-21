---
title: Taxonomies
toc: false
---

```js
import {age, day, repoLink, ghLink, staleReason} from "./components/util.js";
const data = FileAttachment("data/tracker.json").json();
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const taxa = data.repos.filter((r) => r.kind === "taxonomy");
```

# Taxonomies

The cell-type taxonomies the brain ontologies are built from. A taxonomy has no GitHub releases. Its managed artefact is the **CAS JSON** in the repo root, which the export workflow regenerates from the curation tables and publishes under a PURL. The `.rdf` next to it is generated from the JSON. So a taxonomy's versions are the commits to its JSON, and anything an ontology takes from it, JSON or RDF, is dated by the JSON.

```js
const taxRows = taxa.map((r) => ({r, label: r.label, artefact: r.artefact, latest_release: r.latest_release,
  release_count: r.release_count, cadence_days: r.cadence_days, ci: r.ci, purl: r.artefact?.purl}));
display(Inputs.table(taxRows, {
  columns: ["label", "artefact", "latest_release", "release_count", "cadence_days", "ci", "purl"],
  header: {label: "Taxonomy", artefact: "Artefact", latest_release: "Latest version", release_count: "Versions",
           cadence_days: "Typical gap", ci: "Export / CI", purl: "PURL"},
  format: {
    label: (_, i) => repoLink(taxRows[i].r),
    artefact: (a) => (a ? ghLink(a.url, html`<code>${a.file}</code>`) : html`<span class="muted">no JSON in root</span>`),
    latest_release: (v) => (v ? html`${ghLink(v.url, v.tag)} <span class="muted">${day(v.date)} (${age(v.date)})</span>` : ""),
    cadence_days: (n) => (n == null ? "" : `${n} d`),
    ci: (c) => (c ? ghLink(c.url, c.conclusion === "success" ? "✅" : c.conclusion === "failure" ? "❌" : c.conclusion) : ""),
    purl: (u) => (u ? ghLink(u, "JSON PURL") : "")
  },
  layout: "auto",
  select: false
}));
```

## Used by

Every file an ontology takes from a taxonomy. *Current* means the ontology took it in after the taxonomy's latest JSON version: for the JSON, the last commit to its copy in `src/dendrograms` (the templates are generated from it); for the RDF, which its Makefile fetches at build time, its last release.

```js
const usedBy = data.edges.filter((e) => byId.get(e.from)?.kind === "taxonomy").flatMap((e) => e.links.map((l) => ({
  taxonomy: byId.get(e.from), ontology: byId.get(e.to), l,
  file: l.path, lands: (l.file ?? l.lands ?? "").replace("src/ontology/", ""),
  taken: l.refreshed ? `${day(l.refreshed)} (${l.refreshed_by === "commit" ? "commit to the copy" : "release"})` : "",
  state: l.stale, why: staleReason(l, byId.get(e.from), byId.get(e.to))
})));
display(usedBy.length ? Inputs.table(usedBy, {
  columns: ["taxonomy", "ontology", "file", "lands", "taken", "state"],
  header: {taxonomy: "Taxonomy", ontology: "Ontology", file: "File", lands: "Lands in", taken: "Taken in", state: "State"},
  format: {
    taxonomy: repoLink,
    ontology: repoLink,
    file: (f, i) => ghLink(usedBy[i].l.url, html`<code style="font-size:11px">${f}</code>`),
    lands: (f) => html`<code style="font-size:11px">${f}</code>`,
    state: (st, i) => html`<span title=${usedBy[i].why}>${st == null ? "?" : st ? "🔴 stale" : "✓ current"}</span>`
  },
  layout: "auto",
  select: false
}) : html`<p class="muted">No tracked ontology uses a taxonomy.</p>`);
```

<p class="muted" style="font-size:13px">Hover "State" for the comparison. To take a new version, run <code>make</code> in the ontology's <code>src/dendrograms</code> (it downloads the JSON and regenerates the templates), commit, then rebuild and release the ontology.</p>

## Versions

Each dot is a commit to the taxonomy's CAS JSON. Hover for the commit message; click to open it.

```js
const vs = taxa.flatMap((r) => (r.releases ?? []).map((x) => ({taxonomy: r.label, tag: x.tag, name: x.name, date: new Date(x.date), url: x.url})));
display(Plot.plot({
  width,
  height: 50 + 34 * taxa.length,
  marginLeft: 110,
  x: {label: null, grid: true},
  y: {label: null, domain: taxa.map((r) => r.label)},
  marks: [
    Plot.ruleY(taxa.map((r) => r.label), {stroke: "#e9ecef"}),
    Plot.dot(vs, {x: "date", y: "taxonomy", fill: "#2f9e44", r: 4.5, tip: true,
      title: (d) => `${d.taxonomy} ${d.tag}\n${d.date.toISOString().slice(0, 10)}\n${d.name}`, href: "url", target: "_blank"}),
    Plot.ruleX([new Date()], {stroke: "#adb5bd", strokeDasharray: "3,3"})
  ]
}));
```

```js
for (const r of taxa) {
  display(html`<details><summary>${r.label}: ${r.release_count ?? 0} versions of <code>${r.artefact?.file ?? "?"}</code></summary>${Inputs.table(r.releases ?? [], {
    columns: ["tag", "date", "name"],
    header: {tag: "Commit", date: "Date", name: "Message"},
    format: {tag: (t, i) => ghLink(r.releases[i].url, t), date: day},
    layout: "auto",
    rows: 12,
    select: false
  })}</details>`);
}
```
