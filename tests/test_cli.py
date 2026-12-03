import json

from repolight import cli


def test_init_writes_a_map_and_refuses_to_overwrite(monorepo, capsys):
    assert cli.main(["init", str(monorepo)]) == 0
    saved = json.loads((monorepo / ".repolight" / "map.json").read_text(encoding="utf-8"))
    assert saved["version"] == 1 and saved["categories"]
    assert cli.main(["init", str(monorepo)]) == 1  # already exists
    assert cli.main(["init", str(monorepo), "--force"]) == 0
    assert "LMS Mock" in capsys.readouterr().out


def test_dry_run_writes_nothing(monorepo):
    assert cli.main(["init", str(monorepo), "--dry-run"]) == 0
    assert not (monorepo / ".repolight").exists()


def test_doctor_never_prints_keys(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-a-real-value-123")
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "sk-not-a-real-value-123" not in out and "key found" in out


def test_git_output_with_non_ascii_text_is_decoded_as_utf8(tmp_path):
    import subprocess

    from repolight.repo import Repo

    root = tmp_path / "r"
    root.mkdir()
    (root / "a.py").write_text("# 🧪 prueba ñ\nvalue = 'Argüelles'\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    hits = Repo(root).search("prueba")
    assert hits and hits[0]["path"] == "a.py" and "🧪" in hits[0]["text"]
