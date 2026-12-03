# Guided tours

Tours are step-by-step walkthroughs of how something works ("a parent asks about attendance", "how a request is
authenticated"). repolight reads the [CodeTour](https://marketplace.visualstudio.com/items?itemName=vsls-contrib.codetour)
format, so the same files also work in VS Code.

## Where they live

`<repo>/.tours/*.tour`, plus an optional extra folder: `repolight --tours DIR`. The extra folder wins when ids clash.
Tour ids are file names and may only contain letters, digits, `.`, `_` and `-`.

## Format

```json
{
  "title": "1 · A request through the API",
  "description": "From the route to the database and back.",
  "steps": [
    {
      "title": "The route",
      "description": "Every request enters here. Note the auth middleware.",
      "file": "src/api/routes.ts",
      "line": 12,
      "pattern": "router\\.post\\(\"/orders\""
    }
  ]
}
```

- `file` is relative to the repository root. A step without `file` is a text-only step.
- `line` or `selection` (`{start:{line}, end:{line}}`) set the highlighted range.
- **Always add `pattern`** (a regular expression). When present, repolight finds the first matching line, so the tour
  survives edits above it. If the file or the pattern disappears the step is marked as broken instead of pointing at the
  wrong place.

## In the UI

Open **Tours**, pick one, move with ← →, jump from the step map, and press *Ask about this step*: the assistant
receives the step's title and description (read on the server) as context. Deep link: `#tour=<id>&step=<n>`.
