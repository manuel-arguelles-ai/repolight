"""Files the assistant can see besides the open one: those named in the conversation and those the open file imports."""
from repolight import context, providers
from repolight.repo import Repo
from tests.conftest import make_tree


def _repo(tmp_path):
    return Repo(make_tree(tmp_path / "app", {
        "src/tipos.ts": "export const LineaSchema = z.object({ precio: z.number().positive() });\n",
        "src/agente/agente.ts": 'import { LineaSchema } from "../tipos.js";\nimport { x } from "./util";\nexport const f = 1;\n',
        "src/agente/util.ts": "export const x = 2;\n",
        "src/otro.ts": "export const otro = 3;\n",
        ".env": "LLAVE=secreta\n",
    }))


def _build(repo, question, path=None, recent=""):
    return context.build(repo, providers.PROVIDERS["deepseek"], [], path, None, question, recent=recent)


def test_a_file_named_in_the_question_is_included(tmp_path):
    text = _build(_repo(tmp_path), "¿qué valida src/tipos.ts?")
    assert "## Referenced file: src/tipos.ts" in text and "z.number().positive()" in text


def test_a_file_named_in_the_previous_answer_is_included_when_the_user_says_look_at_it(tmp_path):
    text = _build(_repo(tmp_path), "entonces míralo", recent="Abre `src/tipos.ts` y te escribo los ejemplos.")
    assert "## Referenced file: src/tipos.ts" in text


def test_relative_imports_of_the_open_file_are_included(tmp_path):
    text = _build(_repo(tmp_path), "¿qué hace?", path="src/agente/agente.ts")
    assert "## Imported by the open file: src/tipos.ts" in text
    assert "## Imported by the open file: src/agente/util.ts" in text
    assert "src/otro.ts\n```" not in text


def test_secrets_and_unknown_paths_are_never_included(tmp_path):
    text = _build(_repo(tmp_path), "muéstrame .env y src/no-existe.ts")
    assert "LLAVE=secreta" not in text and "Referenced file: src/no-existe.ts" not in text
