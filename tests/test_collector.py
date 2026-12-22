from pathlib import Path

import pytest

from collector.collect import committed_taxonomy_copies, taxonomy_artefact
from collector.deps import parse_dendrogram_makefile, parse_makefile, parse_odk
from collector.graph import plan, release_layers
from collector.urls import Registry, resolve_github, resolve_purl

FIX = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("url,repo,pin,ref,path", [
    ("https://raw.githubusercontent.com/Cellular-Semantics/whole_mouse_brain_ontology/main/wmbo-cl-comp.owl",
     "Cellular-Semantics/whole_mouse_brain_ontology", "branch", "main", "wmbo-cl-comp.owl"),
    ("https://github.com/Cellular-Semantics/whole_human_brain_ontology/raw/main/whbo-pcl-comp.owl",
     "Cellular-Semantics/whole_human_brain_ontology", "branch", "main", "whbo-pcl-comp.owl"),
    ("https://github.com/Cellular-Semantics/whole_mouse_brain_ontology/releases/latest/download/wmbo-pcl-comp.owl",
     "Cellular-Semantics/whole_mouse_brain_ontology", "release", None, "wmbo-pcl-comp.owl"),
    ("https://raw.githubusercontent.com/brain-bican/whole_mouse_brain_taxonomy/refs/heads/main/CCN20230722.rdf",
     "brain-bican/whole_mouse_brain_taxonomy", "branch", "main", "CCN20230722.rdf"),
    ("https://raw.githubusercontent.com/obophenotype/uberon/refs/heads/add-homba-bridge/src/ontology/bridge/x.owl",
     "obophenotype/uberon", "branch", "add-homba-bridge", "src/ontology/bridge/x.owl"),
    ("https://github.com/obophenotype/uberon/releases/download/v2024-01-01/uberon.owl",
     "obophenotype/uberon", "pinned", "v2024-01-01", "uberon.owl"),
    ("https://raw.githubusercontent.com/obophenotype/uberon/v$", "obophenotype/uberon", "pinned", "v$", None),
])
def test_resolve_github(url, repo, pin, ref, path):
    r = resolve_github(url)
    assert (r.repo, r.pin, r.ref, r.path) == (repo, pin, ref, path)


@pytest.mark.parametrize("url", [
    "https://github.com/obophenotype/cell-ontology/issues/2636",
    "https://github.com/obophenotype/ABA_Uberon/blob/master/src/ontology/sources/x.obo",
    "https://github.com/brain-bican/mouse_brain_atlas_ontology",
])
def test_resolve_github_ignores_non_files(url):
    assert resolve_github(url) is None


def test_resolve_purl():
    assert resolve_purl("http://purl.obolibrary.org/obo/cl.owl") == ("cl", "cl.owl")
    assert resolve_purl("http://purl.obolibrary.org/obo/uberon/subsets/mouse-view.owl") == ("uberon", "subsets/mouse-view.owl")
    assert resolve_purl("https://purl.brain-bican.org/ontology/mbao/MBA_1") is None


def test_registry_uses_tracker_yaml():
    from collector.collect import load_config
    reg = Registry(load_config(ROOT / "tracker.yaml")["repos"])
    assert reg.resolve("http://purl.obolibrary.org/obo/cl.owl")[0] == "cl"
    assert reg.resolve("https://raw.githubusercontent.com/brain-bican/mouse_brain_atlas_ontology/main/mbao-base.owl")[0] == "mbao"
    tid, res = reg.resolve("https://raw.githubusercontent.com/Cellular-Semantics/CellMark/main/clm-cl.owl")
    assert tid is None and res.repo == "Cellular-Semantics/CellMark"


def test_parse_odk_cl():
    deps = parse_odk((FIX / "cl-odk.yaml").read_text())
    by = {(d.via, d.name): d for d in deps}
    assert by[("import", "uberon")].url == "http://purl.obolibrary.org/obo/uberon.owl"
    assert by[("import", "mbao")].url.endswith("mouse_brain_atlas_ontology/main/mbao-base.owl")
    # CL merges its imports, so they all land in merged_import.owl
    assert by[("import", "mbao")].file == "src/ontology/imports/merged_import.owl"
    comp = by[("component", "wmbo-cl-comp.owl")]
    assert comp.url.endswith("whole_mouse_brain_ontology/main/wmbo-cl-comp.owl")
    assert comp.file == "src/ontology/components/wmbo-cl-comp.owl"
    # components built locally (no source) are not dependencies
    assert ("component", "mappings.owl") not in by


def test_parse_odk_wmbo_imports_cl_by_purl():
    deps = parse_odk((FIX / "wmbo-odk.yaml").read_text())
    assert any(d.name == "cl" and d.url == "http://purl.obolibrary.org/obo/cl.owl" for d in deps)


def test_parse_odk_without_merging_keeps_per_import_files():
    text = (FIX / "cl-odk.yaml").read_text().replace("use_base_merging: TRUE", "use_base_merging: FALSE")
    by = {(d.via, d.name): d for d in parse_odk(text)}
    assert by[("import", "mbao")].file == "src/ontology/imports/mbao_import.owl"


def test_parse_makefile_pcl():
    urls = {d.url: d for d in parse_makefile((FIX / "pcl.Makefile").read_text())}
    assert "https://github.com/Cellular-Semantics/whole_mouse_brain_ontology/releases/latest/download/wmbo-pcl-comp.owl" in urls
    # named after the rule that downloads it, and merged in as a component
    whbo = urls["https://github.com/Cellular-Semantics/whole_human_brain_ontology/raw/main/whbo-pcl-comp.owl"]
    assert whbo.name == "$(COMPONENTSDIR)/whbo-pcl-comp.owl" and whbo.kind == "content"
    # URLs in comments are skipped
    assert not any("/issues/" in u for u in urls)


def test_parse_makefile_wmbo_taxonomy():
    urls = [d.url for d in parse_makefile((FIX / "wmbo.Makefile").read_text())]
    assert "https://raw.githubusercontent.com/brain-bican/whole_mouse_brain_taxonomy/refs/heads/main/CCN20230722.rdf" in urls


def test_parse_makefile_uberon_pulls_mbao_bridge():
    urls = [d.url for d in parse_makefile((FIX / "uberon.Makefile").read_text())]
    assert any("mouse_brain_atlas_ontology/main/src/ontology/new-bridges" in u for u in urls)


def test_parse_makefile_skips_unused_rules_and_expands_variables():
    deps = {d.url: d for d in parse_makefile((FIX / "dhbao.Makefile").read_text())}
    # BRIDGES = dhba: only its own bridge is built, from the pinned Uberon release
    own = [u for u in deps if u.endswith("uberon-bridge-to-dhba.owl")]
    assert own and all("/uberon/v20" in u for u in own)
    assert not any(u.endswith(("uberon-bridge-to-mba.owl", "uberon-bridge-to-hba.owl")) for u in deps)
    assert deps[own[0]].kind == "content"
    assert any(d.kind == "import" and d.name == "mirror-uberon" for d in deps.values())


def test_parse_makefile_kinds_in_uberon():
    deps = {d.url: d for d in parse_makefile((FIX / "uberon.Makefile").read_text())}
    mbao_base = next(d for u, d in deps.items() if u.endswith("mbao-base.owl"))
    assert mbao_base.kind == "import"  # mirror-allen-mba
    bridge = next(d for u, d in deps.items() if u.endswith("new-uberon-bridge-to-mba.owl"))
    assert bridge.kind == "content" and bridge.name.endswith("uberon-bridge-to-mba.owl")
    assert next(d for u, d in deps.items() if u.endswith("cl.sssom.tsv")).kind == "import"


def L(a, b, pin, kind, path, lands):
    return {"from": a, "to": b, "pin": pin, "kind": kind, "path": path, "lands": lands}


# A small version of the real graph.
LINKS = [
    L("tax", "wmbo", "branch", "content", "CCN.rdf", "components/wmb_taxonomy.owl"),
    L("cl", "wmbo", "purl", "import", "cl.owl", "imports/cl_import.owl"),
    L("uberon", "wmbo", "purl", "import", "uberon.owl", "imports/uberon_import.owl"),
    L("mbao", "wmbo", "branch", "import", "mbao-base.owl", "imports/mba_import.owl"),
    L("wmbo", "cl", "branch", "content", "wmbo-cl-comp.owl", "components/wmbo-cl-comp.owl"),
    L("wmbo", "pcl", "release", "content", "wmbo-pcl-comp.owl", "components/wmbo-pcl-comp.owl"),
    L("cl", "pcl", "purl", "import", "cl.owl", "imports/cl_import.owl"),
    L("cl", "uberon", "purl", "import", "cl.owl", "imports/cl_import.owl"),
    L("uberon", "cl", "purl", "import", "uberon.owl", "imports/uberon_import.owl"),
    # bridge round trip: MBAO builds new-uberon-bridge-to-mba, Uberon serves it back
    L("mbao", "uberon", "branch", "content", "src/ontology/new-bridges/new-uberon-bridge-to-mba.owl", "bridge/uberon-bridge-to-mba.owl"),
    L("uberon", "mbao", "branch", "content", "src/ontology/bridge/uberon-bridge-to-mba.owl", "sources/uberon-bridge-to-mba.owl"),
    L("dmbao", "uberon", "branch", "content", "src/ontology/new-bridges/new-uberon-bridge-to-dmba.owl", "bridge/uberon-bridge-to-dmba.owl"),
    L("uberon", "dmbao", "branch", "content", "src/ontology/bridge/uberon-bridge-to-dmba.owl", "sources/uberon-bridge-to-dmba.owl"),
    L("uberon", "hbao", "branch", "content", "src/ontology/bridge/uberon-bridge-to-hba.owl", "sources/uberon-bridge-to-hba.owl"),
    L("uberon", "mbao", "purl", "import", "mouse-view.owl", "imports/uberon_import.owl"),
]
EDGES = [{"from": a, "to": b, "pin": p} for a, b, p in {(x["from"], x["to"], x["pin"]) for x in LINKS}]
NODES = ["cl", "wmbo", "pcl", "uberon", "mbao", "dmbao", "hbao", "tax"]


def test_release_layers_ignore_branch_edges_and_group_cycles():
    layers, cycles = release_layers(NODES, EDGES)
    assert cycles == [["cl", "uberon"]]
    pos = {n: i for i, layer in enumerate(layers) for n in layer}
    assert pos["cl"] == pos["uberon"] == 0
    assert pos["tax"] == 0
    assert pos["cl"] < pos["wmbo"] < pos["pcl"]


def _ids(xs, group=None):
    return {x["id"] for x in xs if group is None or x["group"] == group}


def test_plan_direct():
    p = plan("wmbo", LINKS, full=False)
    assert _ids(p["before"]) == {"cl", "uberon", "mbao", "tax"}
    assert _ids(p["after"]) == {"cl", "pcl"}


def test_full_after_follows_content_and_stops_at_imports():
    after = {x["id"]: x for x in plan("tax", LINKS, full=True)["after"]}
    assert after["wmbo"]["depth"] == 1
    assert after["cl"]["depth"] == 2 and after["cl"]["path"] == ["tax", "wmbo", "cl"]
    assert after["pcl"]["depth"] == 2 and after["pcl"]["group"] == "do"
    # Uberon imports a slice of CL: listed as a check, not walked further
    assert after["uberon"]["group"] == "check" and after["uberon"]["depth"] == 3
    assert not {"mbao", "dmbao", "hbao"} & set(after)


def test_full_after_import_only_repo_goes_nowhere():
    # CL's users all import it: its full chain is its direct importers
    assert _ids(plan("cl", LINKS, full=True)["after"]) == _ids(plan("cl", LINKS, full=False)["after"])


def test_pass_through_bridge_does_not_leak_to_other_atlases():
    after = _ids(plan("mbao", LINKS, full=True)["after"])
    assert "uberon" in after
    assert not {"dmbao", "hbao"} & after
    before = _ids(plan("hbao", LINKS, full=True)["before"])
    assert before == {"uberon"}  # not MBAO/DMBAO through Uberon's bridge round trips


def test_full_before_follows_content_only():
    before = {x["id"]: x for x in plan("pcl", LINKS, full=True)["before"]}
    assert before["tax"]["depth"] == 2 and before["tax"]["via"] == "wmbo"
    assert "mbao" not in before  # WMBO only imports MBAO terms


# --- taxonomies: the CAS JSON is the managed artefact ---

def test_taxonomy_artefact_is_first_root_json():
    # the export workflow uses `ls *.json | head -n 1`
    root = ["mkdocs.yml", "CCN20230722.rdf", "CCN20230722.json", "README.md", "nanobot.toml"]
    assert taxonomy_artefact(root) == "CCN20230722.json"
    assert taxonomy_artefact(["b.json", "a.json"]) == "a.json"
    assert taxonomy_artefact(["x.rdf"]) is None


def test_dendrogram_makefile_finds_taxonomy_json():
    deps = parse_dendrogram_makefile((FIX / "bgo-dendrograms.Makefile").read_text())
    tax = [d for d in deps if "basal_ganglia_consensus_taxonomy" in d.url]
    assert len(tax) == 1
    d = tax[0]
    assert d.url.endswith("/refs/heads/main/CS20250428.json")
    # the committed copy is renamed, relative to the Makefile's directory
    assert d.file == "src/dendrograms/CCN20250428.json"
    assert (d.via, d.kind) == ("dendrograms", "content")


def _tax(i, file):
    return {"id": i, "repo": f"org/{i}", "default_branch": "main", "artefact": {"file": file}}


def test_committed_taxonomy_copy_is_linked():
    repos = [_tax("wmb-tax", "CCN20230722.json"),
             {"id": "wmbo", "committed": {"dendrograms": {"CCN20230722.json", "CCN20230722_abc_urls.json", "Makefile"}}}]
    [lk] = committed_taxonomy_copies(repos, [])
    assert (lk["from"], lk["to"], lk["pin"], lk["kind"]) == ("wmb-tax", "wmbo", "branch", "content")
    assert lk["file"] == "src/dendrograms/CCN20230722.json"
    assert lk["url"] == "https://raw.githubusercontent.com/org/wmb-tax/refs/heads/main/CCN20230722.json"


def test_committed_taxonomy_copy_not_doubled_when_makefile_fetches_it():
    repos = [_tax("wmb-tax", "CCN20230722.json"),
             {"id": "wmbo", "committed": {"dendrograms": {"CCN20230722.json"}}}]
    existing = [{"from": "wmb-tax", "to": "wmbo", "file": "src/dendrograms/CCN20230722.json"}]
    assert committed_taxonomy_copies(repos, existing) == []
