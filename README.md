# Ontology release tracker

A static site that tracks the releases of the BICAN brain ontologies, the taxonomies
they are built from, and their obophenotype upstreams (CL, PCL, Uberon, BDSO). It also
shows how they depend on each other, so you can see what to release before or after a
given ontology. A GitHub Action rebuilds it every night and publishes it on GitHub Pages.

## Pages

- **Overview**: one row per ontology, with latest release, commits since it, CI, and a status:
  - *stale inputs*: an upstream changed after this repo last took it in
  - *unreleased changes*: commits on the default branch since the last release
  - *up to date*
  - *no releases*: no GitHub releases
- **Dependencies & release order**: the dependency graph and, for a chosen repo, what to
  release or merge before it and what to refresh after it. Also shows the release order
  in steps, release cycles, and every stale link.
- **Release timeline**: every release of every tracked ontology.
- **Taxonomies**: each taxonomy's CAS JSON (latest version, PURL, version history) and
  which ontologies take it in, and whether they have the latest version. The overview and
  timeline list ontologies only; the dependency graph and release plans include taxonomies.
- **Repo details** (`repo?id=<id>`): the repo's inputs and downstream users, file by file,
  with versions and refresh dates.

## Where the data comes from

`collector/` (Python) reads everything from the GitHub API:

- **Which repos are tracked:** `tracker.yaml`. Edit it to add or remove a repo.
- **Dependencies:** read from each repo's `src/ontology/*-odk.yaml` (imports and
  components) and its custom `src/ontology/*.Makefile` (GitHub URLs on non-comment
  lines). Each link gets a pin:

  | pin | URL form | what the downstream needs |
  |---|---|---|
  | `purl` | `purl.obolibrary.org/obo/<id>.owl`, or an ODK import without `mirror_from` | an upstream **release** |
  | `release` | `github.com/<o>/<r>/releases/latest/download/<asset>` | an upstream **release** |
  | `branch` | `raw.githubusercontent.com/<o>/<r>/<branch>/…`, `github.com/<o>/<r>/raw/<branch>/…` | only a **merge** to that branch |
  | `pinned` | `releases/download/<tag>/…`, a tag or `$(VAR)` as the ref | a manual bump |

- **Staleness:** a link is stale when the upstream changed after the downstream last took
  it in.
  - The upstream "changed" at its latest release (purl/release links), or at the last
    commit to the file on the branch (branch links).
  - The downstream "took it in" at the last commit to the committed import or component
    file (ODK links). For files a Makefile fetches at build time, it took them in at its
    last release.
  - If a repo's release process refreshes imports without committing them, the site
    reports those imports as stale when they aren't.
- **Taxonomies** have no GitHub releases. The managed artefact is the CAS JSON in the
  repo root (`<ID>.json`); the export workflow regenerates it from the curation tables
  and generates `<ID>.rdf` from it, and the PURL
  (`purl.brain-bican.org/taxonomy/<ID>/<ID>.json`) points at it. So a taxonomy's
  versions are the commits to its JSON, and every link from a taxonomy (JSON or RDF) is
  dated by the JSON. The RDF's own commits are not used: it is regenerated with fresh
  blank-node ids, so it "changes" without any change in content. The ontologies take
  the JSON in `src/dendrograms` (downloaded by `src/dendrograms/Makefile`, or a
  committed copy with the taxonomy's file name) and generate their templates from it.
- **Kind of link:** *content* (an ODK component, or a Makefile download that becomes
  a component, bridge or template input: comp files, Uberon bridges, taxonomy RDF) or
  *import* (an ODK import, a mirror, a mapping set: a slice of the terms used). Makefile
  variables are expanded, and download rules nothing else in the Makefile uses are
  ignored (each atlas Makefile has rules for every atlas's bridge but builds only its own).
- **Chains:** "direct" lists every repo linked to the selected one. "Full chain" follows
  the change only through content links. Importers are listed at the first step and,
  further on, under *check* (they need a refresh only if they use the changed terms).
  A file served back under the same name (Uberon's atlas bridges) carries the change
  only to that file's users.
- **Release order:** layers over purl/release links only. Branch links don't order
  releases. Repos that import each other's releases (CL ⇄ Uberon) are reported as a
  cycle and share a step.

`tracker.yaml` also lists `discover_orgs`: ODK repos in those orgs that are neither
tracked nor in `exclude` are listed on the overview page as untracked. They are never
added automatically.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/), Node ≥ 20, and a GitHub token (`GITHUB_TOKEN`,
`GH_TOKEN`, or a logged-in `gh`).

```sh
uv sync
npm install
npm run dev          # preview at http://127.0.0.1:3000, reruns the collector on change
npm run build        # static site in dist/
uv run pytest        # collector tests
uv run python -m collector > tracker.json   # just the data
```

Framework caches the collector's output in `src/.observablehq/cache/`. Run `npm run clean`
to collect fresh data. API responses are cached with ETags in `.cache/github/`, so a
rerun mostly gets 304s, which don't count against the rate limit.

## Deploying

`.github/workflows/deploy.yml` runs on every push to `main`, every night, and on demand.
It runs the tests, builds the site with the workflow's `GITHUB_TOKEN`, and deploys to
GitHub Pages. In the repo settings, set Pages to "GitHub Actions".
