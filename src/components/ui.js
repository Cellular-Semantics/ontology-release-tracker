// Shared UI pieces. Colours come from CSS tokens (style.css), so light and dark both work.
import {html} from "npm:htl";

// Status is reserved colour + icon + label, never colour alone.
export const STATUS = {
  "stale inputs": {c: "--serious", icon: "▲", rank: 0, hint: "An input changed after this repo last took it in"},
  "unreleased changes": {c: "--warning", icon: "●", rank: 1, hint: "Commits on the default branch since the last release"},
  "up to date": {c: "--good", icon: "✓", rank: 2, hint: "Released, nothing newer upstream"},
  "no releases": {c: "--neutral", icon: "–", rank: 3, hint: "No GitHub releases"},
  "not accessible": {c: "--critical", icon: "✕", rank: 4, hint: "Private, missing or renamed"}
};
export const STATUS_ORDER = Object.keys(STATUS);

export const PIN = {
  purl: {label: "PURL", text: "imports the latest release through its OBO PURL"},
  release: {label: "latest release", text: "downloads an asset from the latest GitHub release"},
  branch: {label: "branch head", text: "pulls a file from a branch head; a merge is enough"},
  pinned: {label: "pinned", text: "uses a fixed tag or version, bumped by hand"}
};

export function statusChip(status) {
  const s = STATUS[status] ?? STATUS["not accessible"];
  return html`<span class="chip" style=${`--c: var(${s.c})`} title=${s.hint}><span class="ico" aria-hidden="true">${s.icon}</span>${status}</span>`;
}

export function pinChip(pin, kind) {
  const p = PIN[pin];
  const k = kind ? (kind === "content" ? "content" : "terms") : null;
  return html`<span class="chip plain" title=${`${p?.text ?? pin}${k ? `; carries ${k === "content" ? "content merged in as is" : "an import of the terms used"}` : ""}`}>${p?.label ?? pin}${k ? html` · ${k}` : ""}</span>`;
}

export function ciChip(ci) {
  if (!ci) return html`<span class="faint">–</span>`;
  const ok = ci.conclusion === "success";
  const bad = ci.conclusion === "failure";
  const c = ok ? "--good" : bad ? "--critical" : "--neutral";
  return html`<a href=${ci.url} target="_blank" rel="noopener" class="chip" style=${`--c: var(${c})`} title=${`${ci.name}, ${day(ci.date)}`}><span class="ico" aria-hidden="true">${ok ? "✓" : bad ? "✕" : "–"}</span>${ok ? "passing" : bad ? "failing" : ci.conclusion}</a>`;
}

export const day = (iso) => (iso ? iso.slice(0, 10) : "");

export function ageDays(iso, now = new Date()) {
  return iso ? Math.floor((now - new Date(iso)) / 86400000) : null;
}

export function age(iso) {
  const d = ageDays(iso);
  if (d == null) return "";
  if (d < 1) return "today";
  if (d < 60) return `${d} days ago`;
  if (d < 730) return `${Math.round(d / 30)} months ago`;
  return `${(d / 365).toFixed(1)} years ago`;
}

/** A taxonomy is published by committing its CAS JSON; its "release" is the latest commit to it. */
export function releaseLabel(r, rel = r.latest_release) {
  if (!rel) return null;
  return r.artefact ? `${r.artefact.file} @ ${rel.tag}` : rel.tag;
}

export const repoHref = (id) => `./repo?id=${encodeURIComponent(id)}`;
export const planHref = (id, depth) => `./graph?id=${encodeURIComponent(id)}${depth ? `&depth=${depth}` : ""}`;
export const repoLink = (r) => html`<a href=${repoHref(r.id)}>${r.label}</a>`;

export function ghLink(url, text) {
  return url ? html`<a href=${url} target="_blank" rel="noopener">${text}</a>` : text ?? "";
}

export function repoChip(r) {
  const s = STATUS[r.status] ?? STATUS["not accessible"];
  return html`<a class="chip" href=${repoHref(r.id)} style=${`--c: var(${s.c})`} title=${`${r.repo}: ${r.status}`}><span class="ico" aria-hidden="true">${s.icon}</span>${r.label}</a>`;
}

/** Why a link counts as stale, in words. */
export function staleReason(lk, from, to) {
  if (lk.pin === "pinned") {
    if (lk.stale == null) return "unknown (pin is not a release tag)";
    return `${to.label} pins ${from.label} at ${lk.ref}; the latest release is ${lk.upstream_version}`;
  }
  if (lk.stale == null) return "unknown (no release or refresh date to compare)";
  const up = lk.dated_by
    ? `${from.label} updated ${lk.dated_by} on ${day(lk.upstream_changed)}`
    : `${from.label} ${lk.pin === "branch" ? "changed the file" : "released"} on ${day(lk.upstream_changed)}`;
  const down =
    lk.refreshed_by === "commit"
      ? `${to.label} last committed ${lk.file?.split("/").pop()} on ${day(lk.refreshed)}`
      : `${to.label} last released on ${day(lk.refreshed)}`;
  return `${up}; ${down}`;
}

// --- controls that work with Framework's view() (value + "input" event) ---

function asInput(el, value) {
  el.value = value;
  return el;
}

/** Segmented control: one choice of a few. */
export function segmented(options, {value = options[0][0], label} = {}) {
  const el = html`<div class="field">${label ? html`<span class="lbl">${label}</span>` : ""}<div class="seg" role="group" aria-label=${label ?? ""}>${options.map(
    ([v, text]) => html`<button type="button" data-v=${v} aria-pressed=${String(v === value)}>${text}</button>`
  )}</div></div>`;
  asInput(el, value);
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-v]");
    if (!b) return;
    el.value = b.dataset.v;
    for (const x of el.querySelectorAll("button")) x.setAttribute("aria-pressed", String(x === b));
    el.dispatchEvent(new Event("input", {bubbles: true}));
  });
  return el;
}

/** Labelled select. */
export function select(options, {value, format = String, label} = {}) {
  const sel = html`<select>${options.map((o) => html`<option value=${o} selected=${o === value}>${format(o)}</option>`)}</select>`;
  const el = html`<label class="field">${label ? html`<span class="lbl">${label}</span>` : ""}${sel}</label>`;
  asInput(el, sel.value);
  sel.addEventListener("input", (e) => {
    e.stopPropagation();
    el.value = sel.value;
    el.dispatchEvent(new Event("input", {bubbles: true}));
  });
  return el;
}

/** Checkbox with label. */
export function checkbox(label, {value = false} = {}) {
  const box = html`<input type="checkbox" checked=${value}>`;
  const el = html`<label class="check">${box}${label}</label>`;
  asInput(el, value);
  box.addEventListener("input", (e) => {
    e.stopPropagation();
    el.value = box.checked;
    el.dispatchEvent(new Event("input", {bubbles: true}));
  });
  return el;
}

/** Status tiles that double as a filter (click again to clear). */
export function statusTiles(counts, total) {
  const el = html`<div class="tiles" role="group" aria-label="Filter by status">
    <button class="tile" type="button" data-v="" aria-pressed="true">
      <span class="label">All ontologies</span><span class="value">${total}</span><span class="hint">Tracked in tracker.yaml</span>
    </button>
    ${STATUS_ORDER.filter((s) => !["not accessible", "no releases"].includes(s) || counts.get(s)).map((s) => html`<button class="tile" type="button" data-v=${s} aria-pressed="false">
      <span class="label"><span style=${`color: var(${STATUS[s].c})`} aria-hidden="true">${STATUS[s].icon}</span>${s[0].toUpperCase() + s.slice(1)}</span>
      <span class="value">${counts.get(s) ?? 0}</span><span class="hint">${STATUS[s].hint}</span>
    </button>`)}
  </div>`;
  asInput(el, "");
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-v]");
    if (!b) return;
    el.value = el.value === b.dataset.v ? "" : b.dataset.v;
    for (const x of el.querySelectorAll("button")) x.setAttribute("aria-pressed", String(x.dataset.v === el.value));
    el.dispatchEvent(new Event("input", {bubbles: true}));
  });
  return el;
}

/** Plain table: columns [{key, label, num?, render?}], rows objects. */
export function table(rows, columns, {empty = "Nothing to show."} = {}) {
  if (!rows.length) return html`<p class="muted">${empty}</p>`;
  return html`<div class="table-wrap"><table class="t">
    <thead><tr>${columns.map((c) => html`<th class=${c.num ? "num" : ""} scope="col">${c.label}</th>`)}</tr></thead>
    <tbody>${rows.map((r) => html`<tr>${columns.map((c) => html`<td class=${c.num ? "num" : ""}>${c.render ? c.render(r) : r[c.key] ?? ""}</td>`)}</tr>`)}</tbody>
  </table></div>`;
}

// --- theme ---

/** For Generators.observe: notifies "light" | "dark" now and on every toggle. */
export function observeTheme(notify) {
  const root = document.documentElement;
  const get = () => (root.dataset.theme === "dark" ? "dark" : "light");
  notify(get());
  const mo = new MutationObserver(() => notify(get()));
  mo.observe(root, {attributes: true, attributeFilter: ["data-theme"]});
  return () => mo.disconnect();
}

/** Resolved token values (hex), for places that need literal colours (Graphviz). */
export function tokens() {
  const cs = getComputedStyle(document.documentElement);
  const v = (n) => cs.getPropertyValue(n).trim();
  return Object.fromEntries(
    ["page", "surface", "surface-sunk", "ink", "ink-2", "ink-3", "hairline", "rule", "link",
     "good", "warning", "serious", "critical", "neutral",
     "before-fill", "before-ink", "after-fill", "after-ink", "selected-fill", "selected-ink",
     "series-1", "series-2", "series-3"].map((n) => [n, v(`--${n}`)])
  );
}
