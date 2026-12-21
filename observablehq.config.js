// Observable Framework config: https://observablehq.com/framework/config
export default {
  title: "Ontology release tracker",
  root: "src",
  pages: [
    {name: "Dependencies & release order", path: "/graph"},
    {name: "Release timeline", path: "/timeline"},
    {name: "Taxonomies", path: "/taxonomies"},
    {name: "Repo details", path: "/repo"}
  ],
  footer: "Built nightly from GitHub. Dependencies are read from each repo's src/ontology/*-odk.yaml and *.Makefile; what is tracked is set in tracker.yaml.",
  // run Python data loaders in the project's uv environment (httpx, pyyaml)
  interpreters: {".py": ["uv", "run", "--quiet", "python3"]},
  search: false,
  toc: true
};
