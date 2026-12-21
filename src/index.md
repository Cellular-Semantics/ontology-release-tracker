---
title: Overview
---

```js
import {releaseLabel, STATUS, statusChip, ciChip, age, day, repoLink, repoHref, ghLink, statusTiles, segmented, table, planHref} from "./components/ui.js";
const data = FileAttachment("data/tracker.json").json();
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
// ontologies only; taxonomies have their own page
const onts = data.repos.filter((r) => r.kind !== "taxonomy");
const gen = new Date(data.generated_at);
```

# Overview

<p class="lede">Releases of the BICAN brain ontologies and their obophenotype upstreams. The taxonomies they are built from are on the <a href="./taxonomies">Taxonomies</a> page. Updated ${age(data.generated_at)} (${gen.toISOString().slice(0, 16).replace("T", " ")} UTC).</p>

```js
const status = view(statusTiles(d3.rollup(onts, (v) => v.length, (r) => r.status), onts.length));
```

```js
const group = view(segmented([["", "All groups"], ...data.groups.map((g) => [g, g])], {label: "Group"}));
```

```js
const rows = onts
  .filter((r) => (!status || r.status === status) && (!group || r.group === group))
  .sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank || a.label.localeCompare(b.label));

display(html`<div class="card" style="padding: 4px 8px">${table(rows, [
  {label: "Repo", render: (r) => html`<span class="nowrap"><b>${repoLink(r)}</b>${r.note ? html` <span class="faint" title=${r.note}>ⓘ</span>` : ""}</span><span class="sub clip" title=${r.repo}>${r.repo}</span>`},
  {label: "Status", render: (r) => html`${statusChip(r.status)}${r.stale_inputs?.length
    ? html`<span class="sub">from ${r.stale_inputs.map((id, i) => html`${i ? ", " : ""}<a href=${repoHref(id)}>${byId.get(id).label}</a>`)}</span>`
    : ""}`},
  {label: "Latest release", render: (r) => r.latest_release
    ? html`<span class="nowrap">${ghLink(r.latest_release.url, r.latest_release.tag)}${r.latest_release.prerelease ? html` <span class="tag">pre</span>` : ""}</span><span class="sub">${age(r.latest_release.date)}</span>`
    : html`<span class="faint">none</span>`},
  {label: "Commits since", num: true, render: (r) => r.ahead_by ?? html`<span class="faint">–</span>`},
  {label: "Typical gap", num: true, render: (r) => (r.cadence_days != null ? html`<span class="nowrap">${r.cadence_days} d</span>` : html`<span class="faint">–</span>`)},
  {label: "CI", render: (r) => ciChip(r.ci)},
  {label: "", render: (r) => html`<a class="small nowrap" href=${planHref(r.id)} title=${`What to release before and after ${r.label}`}>Plan →</a>`}
], {empty: "No repo matches the filter."})}</div>`);
```

<p class="small muted"><b>Stale inputs</b>: an upstream released (or, for a branch dependency, changed the file) after this repo last took it in. "Took it in" is the last commit to the committed import or component file, or the repo's last release for files fetched at build time. An input from a taxonomy is dated by the taxonomy's CAS JSON (see <a href="./taxonomies">Taxonomies</a>). Each repo's page shows the comparison file by file.</p>

```js
const notes = onts.filter((r) => r.note);
if (notes.length) display(html`<h2>Notes</h2><div class="card">${notes.map((r) => html`<p style="margin:0.3rem 0"><b>${repoLink(r)}</b> <span class="faint small">${r.repo}</span><br>${r.note}</p>`)}</div>`);
```

```js
if (data.untracked.length) display(html`<h2>Untracked ODK repos</h2>
<p class="muted small">ODK repos in the discovery orgs that are neither tracked nor excluded in <code>tracker.yaml</code>.</p>
<div class="card" style="padding: 4px 8px">${table(data.untracked, [
  {label: "Repo", render: (u) => html`<b>${ghLink(u.url, u.repo)}</b><span class="sub">${u.description ?? ""}</span>`},
  {label: "Last push", render: (u) => html`<span class="nowrap">${day(u.pushed_at)}</span>`}
])}</div>`);
```
