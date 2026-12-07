# HollowNeedle — complete Full-stack app command-line tool example app

Want to run your own command-line tool without paying for SaaS? **HollowNeedle** is a free, Apache-2.0-licensed Full-stack app project that you can clone and self-host today. HollowNeedle is a single-file, standard-library-only Python command-line tool for hand knitters with three jobs: a needle-gauge ↔ yarn-weight compatibility matrix lookup, a cast-on yardage estimator that turns gauge p…. Every HollowNeedle feature — every screen, every seed record — is here. [Open HollowNeedle on cenius.ai](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![HollowNeedle demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Video walkthrough](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp)** — see the app in action on the cenius.ai project page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="HollowNeedle command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="HollowNeedle command-line tool screenshot 2"/>

## Features

- Needle gauge ↔ yarn weight matrix
- Cast-on yardage estimator
- Swatch tension record log

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

### Overview

Command-line needle gauge / yarn weight matrix, cast-on yardage estimator and swatch tension log. Standard library only.

### Quickstart

```bash
hollowneedle --help
## or, if installed from source without symlink:
python -m hollowneedle --help
```

### Commands

This CLI exposes **5** subcommands. Each was extracted from the source.

| Command | Source file |
|---------|-------------|
| `hollowneedle add` | `hollowneedle.py` |
| `hollowneedle estimate` | `hollowneedle.py` |
| `hollowneedle list` | `hollowneedle.py` |
| `hollowneedle matrix` | `hollowneedle.py` |
| `hollowneedle swatch` | `hollowneedle.py` |

#### Per-command help

```bash
hollowneedle --help                # top-level help
hollowneedle add --help    # help for `add`
```

### Worked example

1. Verify the CLI is on your PATH: `which hollowneedle` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `hollowneedle --help`.
3. Try the first detected subcommand:

```bash
hollowneedle add --help
```

### Reference

#### Entry points

| Kind | Name | Source |
|------|------|--------|
| Console script | `hollowneedle` | `hollowneedle:main` (pyproject.toml) |

#### Surface index (auto-extracted)

| Kind | Title | Source file |
|------|-------|-------------|
| command | `add` | `hollowneedle.py` |
| command | `estimate` | `hollowneedle.py` |
| command | `list` | `hollowneedle.py` |
| command | `matrix` | `hollowneedle.py` |
| command | `swatch` | `hollowneedle.py` |

### Next steps

_Full guide: [`USAGE.md`](USAGE.md)_

## Architecture

Folder layout: `tests/`. Dependency management and data seeding are both handled by `./install.sh` — run it once, then start the server. Built in Full-stack app (13 files). Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## FAQ

### Can I deploy HollowNeedle on my own infrastructure?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### Can I rebrand or white-label HollowNeedle?

Absolutely. [Open it on cenius.ai](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp) and remix it there — platform modifications come with full rebrand and relicense rights over your derivative, so the result is entirely yours.

### Is HollowNeedle editable without a developer?

The easiest route: [visit the project on cenius.ai](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp), tell the platform what to change, and collect the updated build. No source-editing needed.

### What powers HollowNeedle under the hood?

Powered by Full-stack app. This repo is the real thing — full source, seed data, and all — ready to clone and start up. Highlights include cast-on yardage estimator.

### Can I build a business on HollowNeedle?

Yes. The code is Apache-2.0-licensed — use it, modify it, and ship it commercially. See [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix HollowNeedle on the marketplace](https://cenius.ai/marketplace/p/hollowneedle?ref=gh&utm_campaign=hollowneedle-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
