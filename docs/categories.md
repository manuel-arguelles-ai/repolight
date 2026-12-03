# Categories

Categories give a repository a business-level map: instead of `services/lms-mock/` and `src/modules/agent/` you see
*Mock LMS* and *Chat & agent*. They drive the clickable chips above the file tree, the badges next to folders, and the
context sent to the assistant.

## The map file

`<repo>/.repolight/map.json`:

```json
{
  "version": 1,
  "categories": [
    {
      "id": "chat-agents",
      "name": "Chat & agent",
      "icon": "🤖",
      "description": "The agent loop, tools and prompts.",
      "paths": ["src/modules/agent/**", "prompts/**"]
    }
  ]
}
```

| Field         | Meaning                                                                 |
| ------------- | ----------------------------------------------------------------------- |
| `id`          | Stable identifier (used by the UI and in links).                        |
| `name`        | Short label shown on the chip (max about 3 words).                      |
| `icon`        | One emoji.                                                              |
| `description` | One sentence, shown as a tooltip and given to the assistant.            |
| `paths`       | Directory prefixes (`dir/**` or `dir`) or `fnmatch` globs on the full path. |

A file belongs to the category with the **longest matching path**, so a narrow path can carve an exception out of a
broad one. Files that match nothing simply have no category.

## How `repolight init` suggests them

1. **Layout (offline, no model).** Monorepo containers (`apps/`, `services/`, `packages/`, `libs/`, `modules/`…) are
   expanded so each child is a unit. `src/` and `src/<package>/` are looked through. Every other top-level directory is
   a unit. Units with fewer than 2 files are ignored.
2. **Roles.** The unit's directory name is matched against the `ROLES` table (`api`, `web`, `db`, `auth`, `agents`,
   `ingest`, `tests`, `docs`, `infra`…) to pick a readable name and icon. Units with the same role are merged. Unknown
   names keep their own name, Title Cased, with the first sentence of their `README.md` as description.
3. **Ranking.** At most 10 categories, largest first.
4. **Optional refinement (`--ai`).** A model receives the file list, the start of the README and the draft, and returns
   a renamed or merged version. The answer is validated: invented paths are dropped, names are de-duplicated, and if the
   result is unusable the offline draft is kept. The model call is the only network traffic.

Without a saved map, `repolight` suggests categories when it starts and says so. Run `repolight init` to review and
save them.
