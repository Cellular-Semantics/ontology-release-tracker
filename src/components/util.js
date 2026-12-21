import {html} from "npm:htl";

export const STATUS = {
  "stale inputs": {color: "#d9480f", bg: "#fff4e6", text: "An input changed after this repo last took it in"},
  "unreleased changes": {color: "#a16207", bg: "#fefce8", text: "Commits on the default branch since the last release"},
  "up to date": {color: "#2b8a3e", bg: "#ebfbee", text: "Released, nothing newer upstream"},
  "no releases": {color: "#495057", bg: "#f1f3f5", text: "No GitHub releases"},
  "not accessible": {color: "#495057", bg: "#f1f3f5", text: "Private, missing or renamed"}
};

export const PIN = {
  purl: {label: "PURL", style: "solid", text: "imports the latest release through its OBO PURL"},
  release: {label: "latest release", style: "solid", text: "downloads an asset from the latest GitHub release"},
  branch: {label: "branch head", style: "dashed", text: "pulls a file from a branch head, no release needed"},
  pinned: {label: "pinned", style: "dotted", text: "uses a fixed tag or version, bumped by hand"}
};

export function badge(status) {
  const s = STATUS[status] ?? STATUS["not accessible"];
  return html`<span title=${s.text} style="display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;white-space:nowrap;color:${s.color};background:${s.bg};border:1px solid ${s.color}33">${status}</span>`;
}

export function pinBadge(pin) {
  const p = PIN[pin];
  return html`<span title=${p?.text ?? ""} style="font-size:12px;white-space:nowrap;border-bottom:1px ${p?.style ?? "solid"} currentColor">${p?.label ?? pin}</span>`;
}

export const day = (iso) => (iso ? iso.slice(0, 10) : "");

export function ageDays(iso, now = new Date()) {
  return iso ? Math.floor((now - new Date(iso)) / 86400000) : null;
}

export function age(iso) {
  const d = ageDays(iso);
  if (d == null) return "";
  if (d < 1) return "today";
  if (d < 60) return `${d} d ago`;
  if (d < 730) return `${Math.round(d / 30)} mo ago`;
  return `${(d / 365).toFixed(1)} y ago`;
}

/** A taxonomy is published by committing its CAS JSON; its "release" is the latest commit to it. */
export function releaseLabel(r, rel = r.latest_release) {
  if (!rel) return null;
  return r.artefact ? `${r.artefact.file} @ ${rel.tag}` : rel.tag;
}

export const repoLink = (r) => html`<a href=${`./repo?id=${encodeURIComponent(r.id)}`}>${r.label}</a>`;

export function ghLink(url, text) {
  return url ? html`<a href=${url} target="_blank" rel="noopener">${text}</a>` : text ?? "";
}

/** Why a link counts as stale, in words. */
export function staleReason(lk, from, to) {
  if (lk.pin === "pinned") {
    if (lk.stale == null) return "unknown (pin is not a release tag)";
    return `${to.label} pins ${from.label} at ${lk.ref}; latest release is ${lk.upstream_version}`;
  }
  if (lk.stale == null) return "unknown (no release or refresh date to compare)";
  const up = lk.dated_by
    ? `${from.label} updated ${lk.dated_by} ${day(lk.upstream_changed)}`
    : `${from.label} ${lk.pin === "branch" ? "changed the file" : "released"} ${day(lk.upstream_changed)}`;
  const down =
    lk.refreshed_by === "commit"
      ? `${to.label} last committed ${lk.file?.split("/").pop()} ${day(lk.refreshed)}`
      : `${to.label} last released ${day(lk.refreshed)}`;
  return `${up}; ${down}`;
}
