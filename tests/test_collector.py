from pathlib import Path

import pytest

from collector.deps import parse_makefile, parse_odk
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
    assert by[("import", "mbao")].file == "src/ontology/imports/mbao_import.owl"
    comp = by[("component", "wmbo-cl-comp.owl")]
    assert comp.url.endswith("whole_mouse_brain_ontology/main/wmbo-cl-comp.owl")
    assert comp.file == "src/ontology/components/wmbo-cl-comp.owl"
    # components built locally (no source) are not dependencies
    assert ("component", "mappings.owl") not in by


def test_parse_odk_wmbo_imports_cl_by_purl():
    deps = parse_odk((FIX / "wmbo-odk.yaml").read_text())
    assert any(d.name == "cl" and d.url == "http://purl.obolibrary.org/obo/cl.owl" for d in deps)


def test_parse_makefile_pcl():
    urls = {d.url: d for d in parse_makefile((FIX / "pcl.Makefile").read_text())}
    assert "https://github.com/Cellular-Semantics/whole_mouse_brain_ontology/releases/latest/download/wmbo-pcl-comp.owl" in urls
    assert urls["https://github.com/Cellular-Semantics/whole_human_brain_ontology/raw/main/whbo-pcl-comp.owl"].name == "WHBO_BASE_EXT_URL"
    # URLs in comments are skipped
    assert not any("/issues/" in u for u in urls)


def test_parse_makefile_wmbo_taxonomy():
    urls = [d.url for d in parse_makefile((FIX / "wmbo.Makefile").read_text())]
    assert "https://raw.githubusercontent.com/brain-bican/whole_mouse_brain_taxonomy/refs/heads/main/CCN20230722.rdf" in urls


def test_parse_makefile_uberon_pulls_mbao_bridge():
    urls = [d.url for d in parse_makefile((FIX / "uberon.Makefile").read_text())]
    assert any("mouse_brain_atlas_ontology/main/src/ontology/new-bridges" in u for u in urls)


# CL <-> WMBO: CL takes WMBO's component from main (branch), WMBO imports CL (purl).
# CL <-> Uberon: both import each other by PURL, a real release cycle.
EDGES = [
    {"from": "cl", "to": "wmbo", "pin": "purl"},
    {"from": "wmbo", "to": "cl", "pin": "branch"},
    {"from": "wmbo", "to": "pcl", "pin": "release"},
    {"from": "cl", "to": "pcl", "pin": "purl"},
    {"from": "uberon", "to": "cl", "pin": "purl"},
    {"from": "cl", "to": "uberon", "pin": "purl"},
    {"from": "mbao", "to": "wmbo", "pin": "branch"},
    {"from": "uberon", "to": "mbao", "pin": "purl"},
    {"from": "tax", "to": "wmbo", "pin": "branch"},
]
NODES = ["cl", "wmbo", "pcl", "uberon", "mbao", "tax"]


def test_release_layers_ignore_branch_edges_and_group_cycles():
    layers, cycles = release_layers(NODES, EDGES)
    assert cycles == [["cl", "uberon"]]
    pos = {n: i for i, layer in enumerate(layers) for n in layer}
    assert pos["cl"] == pos["uberon"] == 0
    assert pos["tax"] == 0
    assert pos["cl"] < pos["wmbo"] < pos["pcl"]
    assert pos["mbao"] == 1


def test_plan_direct():
    p = plan("wmbo", EDGES, full=False)
    assert {(x["id"], x["pin"]) for x in p["before"]} == {("cl", "purl"), ("mbao", "branch"), ("tax", "branch")}
    assert {(x["id"], x["pin"]) for x in p["after"]} == {("cl", "branch"), ("pcl", "release")}


def test_plan_full_before_stops_at_branch_edges():
    before = {x["id"]: x for x in plan("wmbo", EDGES, full=True)["before"]}
    # CL is a release input, so CL's own input Uberon must be released first too
    assert before["uberon"]["depth"] == 2 and before["uberon"]["via"] == "cl"
    # MBAO is a branch input: only its merge is needed, its inputs are not walked
    assert set(before) == {"cl", "mbao", "tax", "uberon"}


def test_plan_full_after_follows_all_edges():
    after = {x["id"]: x for x in plan("wmbo", EDGES, full=True)["after"]}
    assert after["uberon"]["via"] == "cl" and after["uberon"]["depth"] == 2
    assert "wmbo" not in after
