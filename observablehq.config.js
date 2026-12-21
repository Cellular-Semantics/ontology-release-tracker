// Observable Framework config: https://observablehq.com/framework/config

// Light by default (whatever the OS says); the toggle stores the choice. Set before
// first paint so there is no flash of the other theme.
const themeScript = `<script>
(() => {
  const t = localStorage.getItem("ort-theme") === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = t;
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-theme-toggle]");
    if (!b) return;
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("ort-theme", next);
  });
  // mark the current page in the top nav
  document.addEventListener("DOMContentLoaded", () => {
    const here = location.pathname.replace(/\.html$/, "").split("/").pop() || "index";
    for (const a of document.querySelectorAll(".hdr nav a")) {
      if (a.dataset.page === here) a.setAttribute("aria-current", "page");
    }
  });
})();
</script>`;

export default {
  title: "Ontology release tracker",
  root: "src",
  style: "style.css",
  head: themeScript,
  header: `<div class="hdr">
  <a class="brand" href="./">BICAN ontology releases</a>
  <nav aria-label="Pages">
    <a href="./" data-page="index">Overview</a>
    <a href="./graph" data-page="graph">Release plan</a>
    <a href="./timeline" data-page="timeline">Timeline</a>
    <a href="./taxonomies" data-page="taxonomies">Taxonomies</a>
    <a href="./repo" data-page="repo">Repo details</a>
  </nav>
  <span class="spacer"></span>
  <button class="theme-toggle" data-theme-toggle type="button" aria-label="Switch between light and dark theme"><span aria-hidden="true">◐</span> <span class="when-light">Dark</span><span class="when-dark">Light</span></button>
</div>`,
  // a few pages: a top nav reads better than a sidebar and leaves the tables full width
  sidebar: false,
  pages: [
    {name: "Release plan", path: "/graph"},
    {name: "Release timeline", path: "/timeline"},
    {name: "Taxonomies", path: "/taxonomies"},
    {name: "Repo details", path: "/repo"}
  ],
  footer: "Built nightly from GitHub. Dependencies are read from each repo's src/ontology/*-odk.yaml and *.Makefile; what is tracked is set in tracker.yaml.",
  // run Python data loaders in the project's uv environment (httpx, pyyaml)
  interpreters: {".py": ["uv", "run", "--quiet", "python3"]},
  search: false,
  toc: false,
  pager: false
};
