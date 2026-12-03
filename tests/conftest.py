from pathlib import Path

import pytest


def make_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return root


@pytest.fixture
def monorepo(tmp_path: Path) -> Path:
    return make_tree(tmp_path / "shop", {
        "README.md": "# shop\n",
        "services/lms-mock/README.md": "# lms\n\nMock LMS service with its own database.\n",
        "services/lms-mock/src/a.ts": "export const a = 1\n",
        "services/lms-mock/src/b.ts": "export const b = 2\n",
        "services/ingest/main.py": "print('x')\n",
        "services/ingest/util.py": "x = 1\n",
        "apps/web/page.tsx": "export default 1\n",
        "apps/web/layout.tsx": "export default 2\n",
        "docs/intro.md": "# intro\n",
        "docs/design.md": "# design\n",
        "tests/test_a.py": "def test_a(): pass\n",
        "tests/test_b.py": "def test_b(): pass\n",
        ".env": "VALUE=1\n",
        "config/prod.pem": "-----BEGIN-----\n",
        "solo/one.txt": "x\n",
    })
