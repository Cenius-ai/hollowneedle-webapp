# Installing HollowNeedle

HollowNeedle is a single-file, standard-library-only command-line tool. "Install" means:
put the file somewhere, optionally put a `hollowneedle` shim on your `PATH`, and you are
done. There is nothing to compile, no service to start and no database to provision.

## 1. Prerequisites

| Requirement | Notes |
| --- | --- |
| Python **3.9 or newer** | `python3 --version`. This is the only prerequisite. |
| A POSIX shell (optional) | Only for `install.sh` and `demo.sh`; bash, sh, zsh and fish users all fine. |
| No network | HollowNeedle never makes a network call at runtime. |
| No privileges | `install.sh` runs as an ordinary user; it never uses `sudo` or a system package manager. |

There is nothing else to install: `requirements.txt` is intentionally empty (standard
library only), and no system libraries, compilers or services are needed.

## 2. Install

From the project directory:

```bash
cd hollowneedle
bash install.sh
```

`install.sh` does exactly four things, then **exits** (it never starts anything long-running):

1. Checks the Python version is 3.9+.
2. Refreshes `pip`, `setuptools` and `wheel` if it can (skipped, not failed, when offline).
3. Installs this project (`pip install --no-build-isolation .`) so the `hollowneedle`
   console script lands on your `PATH`. If that is refused (a managed Python), it retries
   with `--user`, and if the console script still cannot be installed it says so and tells
   you to run the file directly — the tool itself needs no installation.
4. Imports `hollowneedle` once as a self-check, then seeds three demo swatches into
   `~/.hollowneedle/swatches.json` **only if that file does not exist yet**. Re-running
   `install.sh` never duplicates them.

If you would rather not install anything at all, skip this step entirely:

```bash
python3 hollowneedle.py --help
```

## 3. Verify

```bash
hollowneedle --version                 # hollowneedle 1.0.0
hollowneedle matrix --needle 4.0       # exits 0, prints the compatible yarn weights
hollowneedle swatch list               # exits 0, prints the seeded swatches
```

If `hollowneedle` is not found, the install fell back to running in place:

```bash
python3 hollowneedle.py --version
```

## 4. Demo data

`install.sh` seeds three swatches through the tool's own `swatch add` command, so every
command in the README has real content to print. They are ordinary log entries — delete
`~/.hollowneedle/swatches.json` to start a clean log, or point `HOLLOWNEEDLE_HOME` at
another directory.

`bash demo.sh` runs the whole tool end to end against a throwaway directory and never
touches `~/.hollowneedle`.

## 5. Run

```bash
hollowneedle --help
hollowneedle matrix --needle 4.0
hollowneedle matrix --weight worsted
hollowneedle matrix
hollowneedle estimate --weight worsted --gauge 20 --cast-on 120 --length 24
hollowneedle swatch add --weight dk --needle 4.0 --sts 22 --rows 30 --over 4 --label "swatch 1"
hollowneedle swatch list
```

Exit codes: `0` success, `1` user/input error, `2` usage error.

## 6. Test

```bash
python3 -m pytest                              # 62 tests
python3 -m unittest discover -s tests -v       # same suite, no pytest needed
```

The suite is offline, needs no fixtures on disk, and isolates itself with
`HOLLOWNEEDLE_HOME`, so it never reads or writes your real swatch log.

## 7. Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOLLOWNEEDLE_HOME` | `~/.hollowneedle` | Directory holding `swatches.json`. Used by the tests and `demo.sh`; leave it unset for normal use. |

There is no other configuration file, no environment secret, and no `.env`.

## 8. Uninstall

```bash
pip3 uninstall hollowneedle          # removes the console script
rm -rf ~/.hollowneedle               # removes the swatch log (this is your data)
rm -rf <the project directory>
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `hollowneedle: command not found` | Use `python3 hollowneedle.py ...`, or add `~/.local/bin` to `PATH` if the install used `--user`. |
| `python3: command not found` | Install Python 3.9+ from python.org or your platform's packages; `python` usually works too — run `PYTHON=python bash install.sh`. |
| `error: cannot read swatch log: ...` | The log file is not valid JSON. Repair it by hand, or delete it (the path is in the message) to start a new log. |
| `error: unknown needle size` | Metric sizes are 1.5–12.0 mm, US sizes `000`–`17`. Write metric as `4.0` or `4mm`, US as `6` or `us6`. |
