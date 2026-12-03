# repolight

**Pon un foco sobre cualquier código.**

[![CI](https://github.com/manuel-arguelles-ai/repolight/actions/workflows/ci.yml/badge.svg)](https://github.com/manuel-arguelles-ai/repolight/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencias: ninguna](https://img.shields.io/badge/dependencias-ninguna-brightgreen)

[English](README.md) · Español

repolight es un explorador local y de solo lectura para un repositorio Git. Lee tu código, **sugiere categorías de nivel de
negocio** (por ejemplo *Chat y agente*, *Ingesta y RAG*, *Portal*) y te da árbol de archivos, búsqueda, **recorridos
guiados** y un **asistente que responde preguntas sobre el código que estás viendo**. Nada sale de tu máquina salvo la
pregunta que le haces al modelo.

![repolight mostrando categorías, un archivo y una respuesta con citas clicables](docs/images/screenshot.png)

*repolight explorando [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) (MIT). Las categorías de la izquierda las sugirió `repolight init --ai`; la respuesta de la derecha cita archivos y líneas que se abren con un clic.*

## Qué incluye

- **Categorías desde tu propia estructura.** `repolight init` lee el repositorio y propone categorías. Al pulsar una
  categoría el árbol se filtra a ella. El resultado es un archivo simple, `.repolight/map.json`, que puedes editar.
- **Árbol y visor de archivos.** Resaltado de sintaxis, números de línea clicables, Markdown renderizado, imágenes,
  últimos commits por archivo y actividad por carpeta desde `git log`.
- **Búsqueda** con `git grep` en todo el repositorio.
- **Recorridos guiados** en formato [CodeTour](https://marketplace.visualstudio.com/items?itemName=vsls-contrib.codetour):
  los mismos `.tour` funcionan en VS Code. Cada paso usa un `pattern` (regex) y sobrevive a las ediciones.
- **Un asistente que ve lo mismo que tú.** Cada pregunta lleva el árbol, el archivo abierto con sus líneas, tu selección,
  el paso del recorrido, la categoría activa y los resultados de `git grep` de las palabras de tu pregunta. Las
  respuestas llegan en streaming y cada `ruta/archivo:línea` se vuelve un enlace que abre el archivo en esa línea.
- **Trae tu propio modelo.** Anthropic, OpenAI, DeepSeek, Groq, OpenRouter o un modelo local con Ollama.
- **Sin dependencias de ejecución.** Solo la biblioteca estándar de Python: no hay nada que fijar ni auditar al instalar. Las herramientas de desarrollo están fijadas con versión exacta y hashes en `requirements-dev.lock`, y también el backend de compilación y las GitHub Actions. Una página HTML, sin paso de compilación.

## Inicio rápido

```bash
pipx install repolight            # o: pip install repolight
repolight doctor                  # muestra qué claves encuentra y cómo agregar una
repolight init ruta/al/repo       # lee el repo y sugiere categorías (--ai las refina con un modelo)
repolight ruta/al/repo            # abre el explorador en http://127.0.0.1:8790
```

Ejecuta `repolight` dentro de un repositorio para explorar la carpeta actual. Todo funciona sin clave, salvo el panel del
asistente.

## Claves de API

El asistente necesita **una** clave. repolight la lee en el servidor, desde tu entorno, y nunca la envía al navegador, ni
la imprime, ni la guarda en el repositorio.

| Proveedor    | Variable de entorno    | Dónde crear la clave                          | Modelo por defecto       |
| ------------ | ---------------------- | --------------------------------------------- | ------------------------ |
| `anthropic`  | `ANTHROPIC_API_KEY`    | <https://console.anthropic.com/settings/keys> | `claude-haiku-5-5`       |
| `openai`     | `OPENAI_API_KEY`       | <https://platform.openai.com/api-keys>        | `gpt-4.1-mini`           |
| `deepseek`   | `DEEPSEEK_API_KEY`     | <https://platform.deepseek.com/api_keys>      | `deepseek-chat`          |
| `groq`       | `GROQ_API_KEY`         | <https://console.groq.com/keys>               | `openai/gpt-oss-120b`    |
| `openrouter` | `OPENROUTER_API_KEY`   | <https://openrouter.ai/keys>                  | `openai/gpt-4.1-mini`    |
| `ollama`     | ninguna (local)        | <https://ollama.com/download>                 | `qwen2.5-coder`          |

Defínela de una de dos formas:

```bash
# 1. Expórtala en tu shell (agrégala a ~/.zshrc o ~/.bashrc para conservarla)
export ANTHROPIC_API_KEY="tu-clave"

# 2. O guárdala en un archivo de usuario fuera de cualquier repositorio
mkdir -p ~/.config/repolight
echo 'ANTHROPIC_API_KEY=tu-clave' >> ~/.config/repolight/env
chmod 600 ~/.config/repolight/env
```

Luego ejecuta `repolight doctor` para confirmar. Las variables del entorno tienen prioridad sobre el archivo.

- **Elegir proveedor.** `--provider auto` (por defecto) usa la primera clave que encuentre, en el orden Anthropic, OpenAI,
  DeepSeek, Groq, OpenRouter. Fuerza uno con `--provider deepseek`. Cambia el modelo con `--model` o `REPOLIGHT_MODEL`.
- **Local y privado.** `repolight --provider ollama` habla con `http://localhost:11434`: el código no sale de tu máquina.
- **Capas gratuitas.** La de Groq tiene un límite bajo de tokens por minuto; por eso repolight le manda menos contexto.
- **Costo.** Una pregunta envía el árbol (recortado), el archivo abierto y unas pocas coincidencias: normalmente unos
  pocos miles de tokens. `repolight init` sin `--ai` **no** llama a ningún modelo.

## Categorías

```bash
repolight init            # muestra las sugerencias y escribe .repolight/map.json
repolight init --dry-run  # solo muestra
repolight init --ai       # un modelo renombra y fusiona (se valida; si falla, queda el resultado offline)
```

Un archivo pertenece a la categoría cuya ruta coincidente sea **más específica**. Detalle del formato y del algoritmo en
[docs/categories.md](docs/categories.md).

## Recorridos guiados

Pon archivos CodeTour en `<repo>/.tours/*.tour` (o usa `--tours DIR`). Ábrelos con el botón **Tours**, avanza con ← → y
pregunta al asistente por el paso actual. Detalle en [docs/tours.md](docs/tours.md).

## Modelo de seguridad

- Escucha solo en `127.0.0.1`. Se rechazan las peticiones cuyo `Host` u `Origin` no sea el propio servidor (otras webs y
  ataques de DNS rebinding no pueden usarlo).
- Los archivos con pinta de credencial (`.env*` salvo plantillas, `*.pem`, `*.key`, `*secret*`, `*credentials*`,
  `*.tfstate`…) no se listan, no se sirven, no se buscan y no se envían a ningún modelo. Las rutas fuera del repo dan 404.
- Solo lectura: no escribe en el repositorio, salvo `.repolight/map.json` cuando ejecutas `repolight init`.
- El único tráfico de red es la pregunta que haces, al proveedor que elegiste.

Para reportar vulnerabilidades, mira [SECURITY.md](SECURITY.md).

## Referencia de comandos

```text
repolight [serve] [RUTA]   abre el explorador (comando por defecto)
    --port N                 puerto (por defecto 8790)
    --provider NOMBRE        auto | anthropic | openai | deepseek | groq | openrouter | ollama
    --model NOMBRE           nombre del modelo
    --lang en|es|auto        idioma de las respuestas del asistente (por defecto en)
    --tours DIR              carpeta extra de archivos .tour
    --no-map                 no sugerir categorías
    --no-open                no abrir el navegador
repolight init [RUTA]      sugiere categorías y escribe .repolight/map.json  (--ai, --dry-run, --force)
repolight doctor           muestra qué claves hay y cómo configurarlas
```

Para que el asistente responda en español: `repolight --lang es`.

## Desarrollo

```bash
git clone https://github.com/manuel-arguelles-ai/repolight && cd repolight
python -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
pip install --no-deps -e .
pytest && ruff check .
```

Mira [CONTRIBUTING.md](CONTRIBUTING.md) y [docs/architecture.md](docs/architecture.md).

## Licencia

[MIT](LICENSE)
