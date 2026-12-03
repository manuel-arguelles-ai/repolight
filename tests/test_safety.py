import pytest

from repolight.safety import is_secret


@pytest.mark.parametrize("path", [".env", ".env.production", "a/b/.env.local", "cert.pem", "deploy/id_rsa", "aws-credentials.json",
                                  "terraform.tfstate", "app.local.json", "x/service-account-prod.json", "MY_SECRET.txt"])
def test_secrets_are_detected(path):
    assert is_secret(path)


@pytest.mark.parametrize("path", [".env.example", "src/secretary.py", "docs/secretaria.md", "README.md", "src/keyboard.ts", "env.ts"])
def test_ordinary_files_are_not_secrets(path):
    assert not is_secret(path)
