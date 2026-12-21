---
title: Release timeline
toc: false
---

```js
const data = FileAttachment("data/tracker.json").json();
```

# Release timeline

Every GitHub release of the tracked ontologies (up to the 60 most recent per repo). Hover a dot for the tag. Taxonomy versions are on the [Taxonomies](./taxonomies) page.

```js
const since = view(Inputs.radio(new Map([["1 year", 1], ["2 years", 2], ["5 years", 5], ["all", 100]]), {label: "Since", value: 2}));
```

```js
const cutoff = new Date(Date.now() - since * 365.25 * 86400000);
const onts = data.repos.filter((r) => r.kind !== "taxonomy");
const order = onts.map((r) => r.label);
const rel = onts.flatMap((r) => (r.releases ?? []).map((x) => ({repo: r.label, group: r.group, tag: x.tag, date: new Date(x.date), url: x.url})))
  .filter((x) => x.date >= cutoff);
display(Plot.plot({
  width,
  height: 40 + 26 * order.length,
  marginLeft: 110,
  x: {label: null, grid: true, domain: [cutoff, new Date()]},
  y: {label: null, domain: order},
  color: {legend: true, domain: data.groups},
  marks: [
    Plot.ruleY(order, {stroke: "#e9ecef"}),
    Plot.dot(rel, {x: "date", y: "repo", fill: "group", r: 4.5, tip: true, title: (d) => `${d.repo} ${d.tag}\n${d.date.toISOString().slice(0, 10)}`, href: "url", target: "_blank"}),
    Plot.ruleX([new Date()], {stroke: "#adb5bd", strokeDasharray: "3,3"})
  ]
}));
```
