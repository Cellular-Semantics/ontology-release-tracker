---
title: Repo details
---

```js
import {releaseLabel, statusChip, pinChip, ciChip, age, day, repoLink, ghLink, planHref, staleReason, select, table} from "./components/ui.js";
const data = FileAttachment("data/tracker.json").json();
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const initial = new URLSearchParams(location.search).get("id");
const sorted = [...data.repos].sort((a, b) => a.label.localeCompare(b.label));
const id = view(select(sorted.map((r) => r.id), {
  label: "Repo",
  format: (i) => `${byId.get(i).label} (${byId.get(i).repo})`,
  value: byId.has(initial) ? initial : sorted[0].id
}));
```

```js
// keep the URL in step with the selection so the page can be linked to
history.replaceState(null, "", `?id=${encodeURIComponent(id)}`);
const r = byId.get(id);
```

```js
display(html`<div class="repo-head">
  <h1>${r.label}</h1>
  ${statusChip(r.status)}
  <span class="spacer"></span>
  <span class="small">${ghLink(r.url, html`${r.repo} ↗`)}</span>
  <a class="small" href=${planHref(r.id)}>Release plan →</a>
</div>
${r.description ? html`<p class="lede">${r.description}</p>` : ""}
${r.note ? html`<div class="callout warn">${r.note}</div>` : ""}`);
```

```js
const none = html`<span class="faint">–</span>`;
display(html`<div class="tiles stats">
  <div class="card stat"><span class="k">${r.artefact ? "Latest version" : "Latest release"}</span>
    <span class="v">${r.latest_release ? ghLink(r.latest_release.url, r.artefact ? r.latest_release.tag : releaseLabel(r)) : none}</span>
    <span class="s">${r.artefact ? html`commit to <code>${r.artefact.file}</code>, ` : ""}${r.latest_release ? `${day(r.latest_release.date)}, ${age(r.latest_release.date)}${r.latest_release.prerelease ? " · pre-release" : ""}` : "no GitHub releases"}</span></div>
  <div class="card stat"><span class="k">Commits since ${r.artefact ? "version" : "release"}</span>
    <span class="v">${r.ahead_by ?? none}</span>
    <span class="s">${r.artefact ? "not counted: later commits only regenerate the RDF or docs; " : ""}on ${r.default_branch ?? "?"}${r.head ? html`, last ${ghLink(r.head.url, day(r.head.date))}` : ""}</span></div>
  <div class="card stat"><span class="k">Typical gap between ${r.artefact ? "versions" : "releases"}</span>
    <span class="v">${r.cadence_days != null ? `${r.cadence_days} days` : none}</span>
    <span class="s">${r.release_count ?? 0} ${r.artefact ? "versions" : "releases"} in total</span></div>
  <div class="card stat"><span class="k">CI on ${r.default_branch ?? "default branch"}</span>
    <span class="v">${ciChip(r.ci)}</span>
    <span class="s">${r.ci ? `${r.ci.name}, ${day(r.ci.date)}` : "no completed runs"}</span></div>
</div>`);
```

```js
function linkRows(edges, side) {
  return edges.flatMap((e) => e.links.map((l) => ({
    other: byId.get(side === "in" ? e.from : e.to),
    l,
    why: staleReason(l, byId.get(e.from), byId.get(e.to))
  }))).sort((a, b) => (b.l.stale === true) - (a.l.stale === true) || a.other.label.localeCompare(b.other.label));
}
const code = (s) => html`<code class="path">${s}</code>`;
function staleCell(x) {
  const s = x.l.stale;
  const [c, icon, text] = s == null ? ["--neutral", "?", "unknown"] : s ? ["--serious", "▲", "stale"] : ["--good", "✓", "current"];
  return html`<span class="chip" style=${`--c: var(${c})`}><span class="ico" aria-hidden="true">${icon}</span>${text}</span><span class="sub why">${x.why}</span>`;
}
function linkTable(rows, side) {
  return html`<div class="card flush">${table(rows, [
    {label: side === "in" ? "From" : "To", render: (x) => html`<b>${repoLink(x.other)}</b>`},
    {label: "Link", render: (x) => pinChip(x.l.pin, x.l.kind)},
    {label: "Status", render: staleCell},
    {label: "Upstream file", render: (x) => html`${ghLink(x.l.url, code(x.l.path ?? "?"))}${x.l.upstream_version ? html`<span class="sub">${x.l.upstream_version}</span>` : ""}`},
    {label: "Lands in", render: (x) => {
      const f = (x.l.file ?? x.l.lands)?.replace("src/ontology/", "");
      return f ? code(f) : html`<span class="faint">build time</span>`;
    }}
  ], {empty: side === "in" ? "No tracked upstreams." : "No tracked repo uses this one."})}</div>`;
}
const ins = linkRows(data.edges.filter((e) => e.to === id), "in");
const outs = linkRows(data.edges.filter((e) => e.from === id), "out");
```

## Inputs <span class="count">${ins.length}</span>

<p class="muted small">What ${r.label} takes in from other tracked repos. <b>Stale</b> means the upstream released (or, for a branch link, changed the file) after ${r.label} last took it in.</p>

```js
display(linkTable(ins, "in"));
```

## Used by <span class="count">${outs.length}</span>

<p class="muted small">Tracked repos that take something from ${r.label}. When ${r.label} releases, these are the ones to refresh.</p>

```js
display(linkTable(outs, "out"));
```

```js
display(html`<details class="howto"><summary>What the columns mean</summary><div>
<p><b>Link</b> is how the file is fetched: <i>PURL</i> or <i>latest release</i> follow releases; <i>branch head</i> follows merges to the branch; <i>pinned</i> is a fixed tag bumped by hand. <i>content</i> means the file is merged in as is (component, bridge, taxonomy), so its changes reach this repo's users; <i>terms</i> is an import of only the terms used.</p>
<p><b>Status</b> compares the upstream change with the last time this repo took it in: the last commit to the committed import or component file, or this repo's last release when the file is only fetched at build time.</p>
</div></details>`);
```

```js
if (r.external?.length) display(html`<h2>Other GitHub sources</h2>
<p class="muted small">Files ${r.label} pulls from GitHub repos that are not tracked here.</p>
<div class="card flush">${table(r.external, [
  {label: "Repo", render: (x) => ghLink(`https://github.com/${x.repo}`, x.repo)},
  {label: "Link", render: (x) => html`<span style="display:flex;gap:4px;flex-wrap:wrap">${x.pins.map((p) => pinChip(p))}</span>`}
])}</div>`);
```

## ${r.artefact ? "Versions" : "Releases"} <span class="count">${r.release_count ?? 0}</span>

```js
if (r.artefact) display(html`<p class="muted small">A taxonomy is published by committing its CAS JSON, ${ghLink(r.artefact.url, html`<code>${r.artefact.file}</code>`)} (${ghLink(r.artefact.purl, "PURL ↗")}). Each commit to it is a version; the RDF next to it is generated from the JSON.</p>`);
display(html`<div class="card flush">${table((r.releases ?? []).slice(0, 15), [
  {label: r.artefact ? "Commit" : "Tag", render: (x) => html`<b>${ghLink(x.url, x.tag)}</b>${x.prerelease ? html` <span class="tag">pre-release</span>` : ""}`},
  {label: "Published", render: (x) => html`<span class="nowrap">${day(x.date)}</span><span class="sub">${age(x.date)}</span>`},
  {label: r.artefact ? "Message" : "Title", render: (x) => r.artefact ? x.name : x.name && !x.name.includes(x.tag.replace(/^v/, "")) ? x.name : html`<span class="faint">–</span>`}
], {empty: "No GitHub releases."})}</div>
${(r.release_count ?? 0) > 15 ? html`<p class="small faint">Showing the latest 15 of ${r.release_count}. ${ghLink(r.artefact ? `${r.url}/commits/${r.default_branch}/${r.artefact.file}` : `${r.url}/releases`, r.artefact ? "Full history ↗" : "All releases ↗")}</p>` : ""}`);
```

```js
display(html`<p class="small faint">${r.odk_files?.length ? html`Dependencies read from ${r.odk_files.map((f, i) => html`${i ? ", " : ""}<code>${f}</code>`)}.` : "No ODK config found."}</p>`);
if (r.ignored_urls?.length) display(html`<details class="howto"><summary>Ignored Makefile URLs (${r.ignored_urls.length})</summary><div>
<p>These URLs are in rules or variables that nothing else in the Makefile uses (for example download rules for other atlases' bridges), so they are not counted as dependencies.</p>
<ul>${r.ignored_urls.map((x) => html`<li><code class="path">${x.url}</code></li>`)}</ul></div></details>`);
```
