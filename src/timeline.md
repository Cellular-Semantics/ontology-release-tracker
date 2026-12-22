---
title: Release timeline
---

```js
import {segmented, table, ghLink, repoLink, day, observeTheme, tokens} from "./components/ui.js";
const data = FileAttachment("data/tracker.json").json();
const theme = Generators.observe(observeTheme);
```

# Release timeline

<p class="lede">Every GitHub release of the tracked ontologies, one row per repo. Hover a dot for the tag; click it to open the release. Taxonomy versions are on the <a href="./taxonomies">Taxonomies</a> page.</p>

```js
const sinceInput = segmented([["1", "1 year"], ["2", "2 years"], ["5", "5 years"], ["100", "All"]], {label: "Since", value: "2"});
const modeInput = segmented([["chart", "Chart"], ["table", "Table"]], {label: "View", value: "chart"});
display(html`<div class="toolbar">${sinceInput}${modeInput}</div>`);
```

```js
const since = Generators.input(sinceInput);
const mode = Generators.input(modeInput);
```

```js
const cutoff = new Date(Date.now() - Number(since) * 365.25 * 86400000);
const onts = data.repos.filter((r) => r.kind !== "taxonomy");
const order = onts.map((r) => r.label);
const byLabel = new Map(onts.map((r) => [r.label, r]));
const rel = onts
  .flatMap((r) => (r.releases ?? []).map((x) => ({repo: r.label, id: r.id, group: r.group, tag: x.tag, date: new Date(x.date), url: x.url, pre: x.prerelease})))
  .filter((x) => x.date >= cutoff);
```

```js
theme; // redraw on theme change
const T = tokens();
const chart = Plot.plot({
  width,
  height: 56 + 30 * order.length,
  marginLeft: 118,
  marginTop: 8,
  style: {fontFamily: "var(--font-ui)", fontSize: "12.5px", color: T["ink-2"], background: "transparent"},
  x: {label: null, grid: true, domain: [cutoff, new Date()], tickFormat: Number(since) <= 2 ? "%b %Y" : "%Y"},
  y: {label: null, domain: order, tickSize: 0, tickPadding: 10},
  color: {domain: data.groups, range: [T["series-1"], T["series-2"], T["series-3"]], legend: true},
  marks: [
    Plot.gridX({stroke: T.hairline, strokeOpacity: 1}),
    Plot.ruleY(order, {stroke: T.hairline}),
    Plot.ruleX([new Date()], {stroke: T["ink-3"], strokeDasharray: "2,3"}),
    Plot.dot(rel, {
      x: "date", y: "repo", r: 5.5, fill: "group", stroke: T.surface, strokeWidth: 1.5,
      href: "url", target: "_blank",
      channels: {Tag: "tag", Group: "group"},
      tip: {format: {x: (d) => d.toISOString().slice(0, 10), y: true, fill: false, Group: true, Tag: true}}
    })
  ]
});
```

```js
display(mode === "chart"
  ? html`<div class="card">${chart}</div>`
  : html`<div class="card" style="padding: 4px 8px">${table(
      [...rel].sort((a, b) => b.date - a.date),
      [
        {label: "Released", render: (x) => html`<span class="nowrap">${x.date.toISOString().slice(0, 10)}</span>`},
        {label: "Repo", render: (x) => repoLink(byLabel.get(x.repo))},
        {label: "Group", render: (x) => html`<span class="muted">${x.group}</span>`},
        {label: "Tag", render: (x) => html`${ghLink(x.url, x.tag)}${x.pre ? html` <span class="tag">pre-release</span>` : ""}`}
      ],
      {empty: "No releases in this period."}
    )}</div>`);
```

<p class="small muted">${rel.length} releases since ${day(cutoff.toISOString())}. The dashed line is today.</p>
