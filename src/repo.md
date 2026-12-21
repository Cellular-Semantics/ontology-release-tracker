---
title: Repo details
---

```js
import {releaseLabel, badge, pinBadge, age, day, repoLink, ghLink, staleReason} from "./components/util.js";
const data = FileAttachment("data/tracker.json").json();
```

```js
const byId = new Map(data.repos.map((r) => [r.id, r]));
const initial = new URLSearchParams(location.search).get("id");
const id = view(Inputs.select(data.repos.map((r) => r.id), {
  label: "Repo",
  format: (i) => `${byId.get(i).label} (${byId.get(i).repo})`,
  value: byId.has(initial) ? initial : data.repos[0].id
}));
```

```js
// keep the URL in step with the selection so the page can be linked to
history.replaceState(null, "", `?id=${encodeURIComponent(id)}`);
const r = byId.get(id);
```

# ${r.label}

```js
display(html`<p>${badge(r.status)} ${ghLink(r.url, r.repo)} · <a href=${`./graph?id=${encodeURIComponent(r.id)}`}>release plan</a></p>`);
```

${r.description ? html`<p>${r.description}</p>` : ""}
${r.note ? html`<div class="warning">${r.note}</div>` : ""}

```js
display(html`<div class="grid grid-cols-4">
  <div class="card"><h2>${r.artefact ? "Latest version" : "Latest release"}</h2><span class="big">${r.latest_release ? ghLink(r.latest_release.url, releaseLabel(r)) : "none"}</span>
    <div class="muted">${r.latest_release ? `${day(r.latest_release.date)} (${age(r.latest_release.date)})${r.latest_release.prerelease ? ", pre-release" : ""}` : ""}</div></div>
  <div class="card"><h2>Commits since</h2><span class="big">${r.ahead_by ?? "–"}</span>${r.artefact ? html`<div class="muted">not counted: later commits only regenerate the RDF or docs</div>` : ""}
    <div class="muted">on ${r.default_branch ?? ""}${r.head ? html`, last ${ghLink(r.head.url, day(r.head.date))}` : ""}</div></div>
  <div class="card"><h2>Typical gap between ${r.artefact ? "versions" : "releases"}</h2><span class="big">${r.cadence_days != null ? `${r.cadence_days} d` : "–"}</span>
    <div class="muted">${r.release_count ?? 0} ${r.artefact ? "versions" : "releases"} in total</div></div>
  <div class="card"><h2>CI on ${r.default_branch ?? ""}</h2><span class="big">${r.ci ? ghLink(r.ci.url, r.ci.conclusion) : "–"}</span>
    <div class="muted">${r.ci ? `${r.ci.name}, ${day(r.ci.date)}` : "no completed runs"}</div></div>
</div>`);
```

## Inputs (upstreams)

```js
function linkRows(edges, side) {
  return edges.flatMap((e) => e.links.map((l) => ({
    repo: byId.get(side === "in" ? e.from : e.to),
    pin: e.pin,
    kind: l.kind,
    path: l.path,
    file: (l.file ?? l.lands)?.replace("src/ontology/", "") ?? "(build time)",
    upstream: [l.upstream_version, day(l.upstream_changed)].filter(Boolean).join(" · "),
    refreshed: l.refreshed ? `${day(l.refreshed)} · ${l.refreshed_by}` : "",
    stale: l.stale,
    why: staleReason(l, byId.get(e.from), byId.get(e.to)),
    lands: l.lands,
    url: l.url
  })));
}
function linkTable(rows) {
  if (!rows.length) return html`<p class="muted">None found.</p>`;
  return Inputs.table(rows, {
    columns: ["repo", "pin", "kind", "stale", "path", "file", "upstream", "refreshed"],
    header: {repo: "Repo", pin: "Link", kind: "Carries", path: "Upstream file", file: "Lands in", upstream: "Upstream version", refreshed: "Taken in", stale: "Stale?"},
    format: {
      repo: repoLink,
      pin: pinBadge,
      path: (p, i) => ghLink(rows[i].url, html`<code style="font-size:11px">${p ?? "?"}</code>`),
      kind: (k) => (k === "content" ? "content" : "terms"),
      file: (f) => html`<code style="font-size:11px">${f}</code>`,
      stale: (s, i) => html`<span title=${rows[i].why}>${s == null ? "?" : s ? "🔴 yes" : "no"}</span>`
    },
    layout: "auto",
    rows: 15,
    select: false
  });
}
display(linkTable(linkRows(data.edges.filter((e) => e.to === id), "in")));
```

<p class="muted" style="font-size:13px">"Carries": <i>content</i> = the file is merged in as is (component, bridge, taxonomy), so its changes pass on to this repo's users; <i>terms</i> = an import of the terms this repo uses. "Taken in" is the last commit to the committed import or component file (<i>commit</i>), or the repo's last release when the file is only fetched at build time (<i>release</i>). Hover "Stale?" for the comparison.</p>

## Used by (downstreams)

```js
display(linkTable(linkRows(data.edges.filter((e) => e.from === id), "out")));
```

```js
if (r.external?.length) display(html`<h2>Other GitHub sources</h2>
<p class="muted">Files this repo pulls from GitHub repos that are not tracked here.</p>
<ul>${r.external.map((x) => html`<li>${ghLink(`https://github.com/${x.repo}`, x.repo)} <span class="muted">(${x.pins.join(", ")})</span></li>`)}</ul>`);
```

```js
if (r.ignored_urls?.length) display(html`<details><summary class="muted">Ignored Makefile URLs (${r.ignored_urls.length})</summary>
<p class="muted" style="font-size:12px">On non-comment lines, but in rules or variables nothing else in the Makefile uses (e.g. download rules for other atlases' bridges), so they are not counted as dependencies.</p>
<ul style="font-size:12px">${r.ignored_urls.map((x) => html`<li><code>${x.url}</code></li>`)}</ul></details>`);
```

## ${r.artefact ? "Versions" : "Releases"}

```js
if (r.artefact) display(html`<p class="muted">A taxonomy is published by committing its CAS JSON, ${ghLink(r.artefact.url, html`<code>${r.artefact.file}</code>`)} (PURL ${ghLink(r.artefact.purl, r.artefact.purl)}). Each commit to it is a version. The RDF next to it is generated from the JSON.</p>`);
```

```js
display(Inputs.table(r.releases ?? [], {
  columns: r.artefact ? ["tag", "date", "name"] : ["tag", "date", "name", "prerelease"],
  header: {tag: r.artefact ? "Commit" : "Tag", date: "Published", name: r.artefact ? "Message" : "Title", prerelease: "Pre-release"},
  format: {tag: (t, i) => ghLink(r.releases[i].url, t), date: day, prerelease: (x) => (x ? "yes" : "")},
  layout: "auto",
  rows: 12,
  select: false
}));
```

<p class="muted" style="font-size:12px">${r.odk_files?.length ? html`Dependencies read from ${r.odk_files.map((f, i) => html`${i ? ", " : ""}<code>${f}</code>`)}.` : "No ODK config found."}</p>
