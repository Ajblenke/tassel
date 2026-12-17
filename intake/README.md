# intake

This folder files course uploads and checks them with code.

Intake converts a file to Markdown, lints it, matches it to a class, assigns a source level, and stores the record.
No model is called during intake.

## Flow

1. `cli.py` reads the command and input file.
2. `extract.py` converts the file to Markdown and enforces size limits.
3. `lint.py` checks the upload and returns findings.
4. `match.py` guesses the class for the upload.
5. `authority.py` assigns and compares source levels.
6. `store.py` saves the upload, its record, its original, and `sources.json`.

## Files

| File | What it does |
| --- | --- |
| `cli.py` | Runs `course add`, `course check`, and related commands. |
| `extract.py` | Converts an upload to Markdown and enforces size limits. |
| `lint.py` | Checks an upload and returns findings. |
| `match.py` | Guesses the class for an upload. |
| `authority.py` | Defines source levels and replacement rules. |
| `store.py` | Saves uploads, records, originals, and `sources.json`. |

## Run

From the repo root:

```bash
.venv/bin/course check <file>
.venv/bin/course add --sandbox <sandbox> --semester fall-2026
```

## Related docs

- [docs/decisions.md](../docs/decisions.md) for current rules.
- [docs/contracts.md](../docs/contracts.md) for interfaces.
- [tests/test_intake.py](../tests/test_intake.py) for intake tests.
