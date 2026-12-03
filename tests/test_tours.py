import json

from repolight.repo import Repo
from repolight.tours import Tours

from .conftest import make_tree


def tour(tmp_path, steps):
    root = make_tree(tmp_path / "r", {"a.py": "x = 1\ndef run():\n    return 2\n"})
    make_tree(root, {".tours/t.tour": json.dumps({"title": "T", "steps": steps})})
    return Tours(Repo(root))


def test_pattern_finds_the_line_even_if_it_moved(tmp_path):
    t = tour(tmp_path, [{"file": "a.py", "line": 1, "pattern": r"def run", "description": "d"}])
    step = t.get("t")["steps"][0]
    assert (step["from"], step["broken"]) == (2, False)


def test_missing_file_and_stale_pattern_are_flagged(tmp_path):
    t = tour(tmp_path, [{"file": "nope.py", "line": 1}, {"file": "a.py", "pattern": "gone", "line": 1}, {"title": "text only"}])
    result = t.get("t")
    assert [s["broken"] for s in result["steps"]] == [True, True, False]
    assert result["broken"] == 2


def test_ids_are_only_looked_up_never_used_as_paths(tmp_path):
    t = tour(tmp_path, [{"title": "x"}])
    assert t.get("../../etc/passwd") is None
    assert [x["id"] for x in t.list()] == ["t"]
