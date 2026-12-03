from repolight import mapping
from repolight.repo import Repo


def names(cats):
    return {c.name: c for c in cats}


def test_detects_monorepo_units_and_roles(monorepo):
    cats = names(mapping.detect(Repo(monorepo).files(), monorepo))
    assert "LMS Mock" in cats and cats["LMS Mock"].paths == ["services/lms-mock/**"]
    assert cats["LMS Mock"].description.startswith("Mock LMS service")  # taken from the folder README
    assert "Frontend" in cats and "Docs" in cats and "Tests & evals" in cats
    assert "Ingestion & pipelines" in cats


def test_secrets_and_tiny_folders_do_not_become_categories(monorepo):
    files = Repo(monorepo).files()
    assert ".env" not in files and "config/prod.pem" not in files
    assert not any(c.paths == ["solo/**"] for c in mapping.detect(files, monorepo))


def test_assign_prefers_the_most_specific_path():
    broad = mapping.Category("a", "A", "x", "", ["src/**"])
    narrow = mapping.Category("b", "B", "x", "", ["src/agent/**"])
    assert mapping.assign(["src/agent/loop.py", "src/ui.py", "docs/x.md"], [broad, narrow]) == [1, 0, -1]


def test_pattern_matching_rules():
    assert mapping.pattern_matches("src/a/b.py", "src/**")
    assert mapping.pattern_matches("src/a/b.py", "src")
    assert not mapping.pattern_matches("srcx/b.py", "src")
    assert mapping.pattern_matches("a/test_x.py", "a/test_*.py")


def test_single_package_src_is_expanded():
    files = [f"src/mylib/{m}/f{i}.py" for m in ("cli", "core") for i in range(3)]
    cats = mapping.detect(files)
    assert {c.paths[0] for c in cats} == {"src/mylib/cli/**", "src/mylib/core/**"}


def test_refined_answer_is_validated():
    files = ["src/agent/a.py", "src/agent/b.py", "web/x.tsx"]
    good = ('{"categories":[{"name":"Agent","icon":"🤖","description":"d","paths":["src/agent/**","nope/**"]},'
            '{"name":"Ghost","icon":"👻","description":"d","paths":["missing/**"]}]}')
    cats = mapping.parse_refined("Sure!\n" + good, files)
    assert [c.name for c in cats] == ["Agent"]
    assert cats[0].paths == ["src/agent/**"]  # invented path dropped
    assert mapping.parse_refined("not json", files) is None
    assert mapping.parse_refined('{"categories": "x"}', files) is None


def test_refine_falls_back_when_the_model_fails():
    proposal = [mapping.Category("a", "A", "x", "", ["src/**"])]

    def broken(system, prompt):
        raise RuntimeError("quota")

    assert mapping.refine(["src/a.py"], proposal, None, broken) == proposal


def test_save_and_load_roundtrip(tmp_path):
    cats = [mapping.Category("a", "Alpha", "🅰️", "first", ["a/**"])]
    mapping.save(tmp_path, cats)
    assert mapping.load(tmp_path) == cats


def test_dot_directories_keep_their_leading_dot():
    assert mapping.pattern_matches(".github/workflows/ci.yml", ".github/**")
    assert not mapping.pattern_matches("github/workflows/ci.yml", ".github/**")


def test_flat_package_under_src_stays_one_category():
    files = [f"src/mylib/mod{i}.py" for i in range(6)] + ["src/mylib/static/index.html", "tests/test_a.py", "tests/test_b.py"]
    cats = mapping.detect(files)
    assert "src/mylib/**" in [p for c in cats for p in c.paths]
    flags = mapping.assign(files, cats)
    assert flags[0] != -1  # the package code belongs to a category
