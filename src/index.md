---
title: Overview
toc: false
---

```js
import {releaseLabel, STATUS, badge, age, day, repoLink, ghLink} from "./components/util.js";
const data = FileAttachment("data/tracker.json").json();
```

# Ontology release tracker

Releases of the BICAN brain ontologies and their obophenotype upstreams. The taxonomies they are built from are on the [Taxonomies](./taxonomies) page. Data collected ${new Date(data.generated_at).toLocaleString()}.

```js
// ontologies only; taxonomies have their own page
const onts = data.repos.filter((r) => r.kind !== "taxonomy");
const counts = d3.rollup(onts, (v) => v.length, (r) => r.status);
display(html`<div class="grid grid-cols-4">${
  ["stale inputs", "unreleased changes", "up to date", "no releases"].filter((s) => s !== "no releases" || counts.get(s)).map((s) => html`<div class="card">
    <h2>${badge(s)}</h2>
    <span class="big">${counts.get(s) ?? 0}</span>
    <div class="muted" style="font-size:12px">${STATUS[s].text}</div>
  </div>`)
}</div>`);
```

```js
const groupFilter = view(Inputs.checkbox(data.groups, {label: "Groups", value: data.groups}));
```

```js
const rows = onts
  .filter((r) => groupFilter.includes(r.group))
  .map((r) => ({
    repo: r,
    group: r.group,
    release: r.latest_release,
    released: r.latest_release?.date ? new Date(r.latest_release.date) : null,
    since: r.ahead_by,
    cadence: r.cadence_days,
    ci: r.ci,
    status: r.status,
    stale: r.stale_inputs ?? []
  }));
const byId = new Map(data.repos.map((r) => [r.id, r]));
display(Inputs.table(rows, {
  columns: ["repo", "group", "release", "released", "since", "cadence", "ci", "status", "stale"],
  header: {
    repo: "Repo", group: "Group", release: "Latest release", released: "Released",
    since: "Commits since", cadence: "Typical gap", ci: "CI", status: "Status", stale: "Stale inputs from"
  },
  format: {
    repo: (r) => html`${repoLink(r)}${r.note ? html` <span title=${r.note}>⚠️</span>` : ""}`,
    release: (rel, i) => (rel ? html`${ghLink(rel.url, releaseLabel(rows[i].repo))}${rel.prerelease ? html` <span class="muted">(pre-release)</span>` : ""}` : html`<span class="muted">none</span>`),
    released: (d) => (d ? html`<span title=${d.toISOString().slice(0, 10)}>${age(d.toISOString())}</span>` : ""),
    since: (n) => (n == null ? "" : n),
    cadence: (n) => (n == null ? "" : `${n} d`),
    ci: (c) => (c ? ghLink(c.url, c.conclusion === "success" ? "✅" : c.conclusion === "failure" ? "❌" : c.conclusion) : ""),
    status: badge,
    stale: (ids) => (ids.length ? html`${ids.map((id, i) => html`${i ? ", " : ""}${repoLink(byId.get(id))}`)}` : "")
  },
  sort: "status",
  rows: 30,
  layout: "auto",
  select: false
}));
```

**Reading the table.** *Stale inputs* means an upstream released (or, for a branch dependency, changed the file) after this repo last took it in. "Took it in" is the last commit to the committed import or component file when the repo has one, otherwise the repo's last release. An input from a taxonomy is dated by the taxonomy's CAS JSON (see [Taxonomies](./taxonomies)). The [dependency page](./graph) explains each case and gives the order to release in.

```js
const notes = onts.filter((r) => r.note);
if (notes.length) display(html`<h2>Notes</h2><ul>${notes.map((r) => html`<li>${repoLink(r)} (${r.repo}): ${r.note}</li>`)}</ul>`);
```

```js
if (data.untracked.length) display(html`<h2>Untracked ODK repos</h2>
<p class="muted">ODK repos in ${data.untracked.length > 0 ? "the discovery orgs" : ""} that are neither tracked nor excluded in <code>tracker.yaml</code>.</p>
<ul>${data.untracked.map((u) => html`<li>${ghLink(u.url, u.repo)}${u.description ? html`: ${u.description}` : ""} <span class="muted">(last push ${day(u.pushed_at)})</span></li>`)}</ul>`);
```
