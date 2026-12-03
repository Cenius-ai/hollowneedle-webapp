# Using hollowneedle

## Overview

Command-line needle gauge / yarn weight matrix, cast-on yardage estimator and swatch tension log. Standard library only.

## Quickstart

```bash
hollowneedle --help
# or, if installed from source without symlink:
python -m hollowneedle --help
```

## Commands

This CLI exposes **5** subcommands. Each was extracted from the source.

| Command | Source file |
|---------|-------------|
| `hollowneedle add` | `hollowneedle.py` |
| `hollowneedle estimate` | `hollowneedle.py` |
| `hollowneedle list` | `hollowneedle.py` |
| `hollowneedle matrix` | `hollowneedle.py` |
| `hollowneedle swatch` | `hollowneedle.py` |

### Per-command help

```bash
hollowneedle --help                # top-level help
hollowneedle add --help    # help for `add`
```

## Worked example

1. Verify the CLI is on your PATH: `which hollowneedle` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `hollowneedle --help`.
3. Try the first detected subcommand:

```bash
hollowneedle add --help
```

## Reference

### Entry points

| Kind | Name | Source |
|------|------|--------|
| Console script | `hollowneedle` | `hollowneedle:main` (pyproject.toml) |

### Surface index (auto-extracted)

| Kind | Title | Source file |
|------|-------|-------------|
| command | `add` | `hollowneedle.py` |
| command | `estimate` | `hollowneedle.py` |
| command | `list` | `hollowneedle.py` |
| command | `matrix` | `hollowneedle.py` |
| command | `swatch` | `hollowneedle.py` |

## Next steps

- Read [INSTALL.md](./INSTALL.md) if anything in the Quickstart didn't work.
- Inspect `.env.example` for the full list of environment variables this project understands.
- See [README.md](./README.md) for the architecture diagram + feature list.
