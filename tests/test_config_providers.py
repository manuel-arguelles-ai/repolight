from repolight import config, providers


def test_parse_env_accepts_common_shapes():
    text = "# c\nexport A=1\nB='two words'\nC=\"3\"\n\nbad line\nD=a=b\n"
    assert config.parse_env(text) == {"A": "1", "B": "two words", "C": "3", "D": "a=b"}


def test_env_file_never_overrides_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "repolight").mkdir()
    (tmp_path / "repolight" / "env").write_text("OPENAI_API_KEY=from-file\nGROQ_API_KEY=file-groq\n")
    merged = config.load_env({"OPENAI_API_KEY": "from-env"})
    assert merged["OPENAI_API_KEY"] == "from-env" and merged["GROQ_API_KEY"] == "file-groq"


def test_auto_follows_priority_and_ollama_is_never_automatic():
    assert providers.choose("auto", {}) is None
    assert providers.choose("auto", {"GROQ_API_KEY": "g", "OPENAI_API_KEY": "o"}).name == "openai"
    assert providers.choose("anthropic", {}) is None
    assert providers.choose("ollama", {}).name == "ollama"


def test_model_precedence():
    p = providers.PROVIDERS["openai"]
    assert providers.model_for(p, None, {}) == p.default_model
    assert providers.model_for(p, None, {"REPOLIGHT_MODEL": "m1"}) == "m1"
    assert providers.model_for(p, "m2", {"REPOLIGHT_MODEL": "m1"}) == "m2"


def test_scrub_hides_keys():
    assert "sk-abcdefgh12345" not in providers.scrub("bad key sk-abcdefgh12345 here")


def test_requests_identify_as_repolight_and_never_as_python_urllib():
    for name, provider in providers.PROVIDERS.items():
        request = providers._request(provider, "k", "m", "system", [{"role": "user", "content": "q"}])
        assert request.get_header("User-agent", "").startswith("repolight/"), name
