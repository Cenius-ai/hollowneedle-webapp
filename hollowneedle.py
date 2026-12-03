#!/usr/bin/env python3
"""HollowNeedle -- needle gauge, yarn weight and swatch tension for hand-knitters.

Three jobs, one file, standard library only:
  1. matrix    needle gauge <-> yarn weight compatibility, metric or US notation
  2. estimate  cast-on yardage estimate with the wastage allowance stated
  3. swatch    append-only swatch tension log at ~/.hollowneedle/swatches.json

Exit-code contract (documented in --help too):
  0  success
  1  user / input error   (unknown size, bad number, corrupt data file)
  2  usage error          (unknown flag, missing subcommand)

Design source of truth -- terminal surface, calm-precise, compact.
Not a web surface: these tokens govern the text layout of the output.
  surface      terminal dark        (the only honest CLI surface; no panels)
  text         primary #e6e9e7, secondary #a8b2ad on a near-black terminal
  accent       oklch(0.58 0.12 157) == #2b8f5d, for primary status only
  type         system monospace, one ramp:
                 heading  = UPPERCASE, column 0
                 label    = lowercase, 2-space indent, padded to a shared column
                 body     = 4-space indent
  rules        ASCII separators ("-----") only: the output contract is plain
               ASCII, no colour, no unicode box art, no line past 100 columns
  signal       status is always spelled out ("on-gauge" / "off-gauge"), never
               carried by colour alone
  shape        aligned columns, no chrome, no decorative borders

Environment (documented in INSTALL.md):
  HOLLOWNEEDLE_HOME   override the ~/.hollowneedle data directory (tests, demos)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

VERSION = "1.0.0"
PROG = "hollowneedle"

EXIT_OK = 0
EXIT_USER = 1
EXIT_USAGE = 2

DATA_DIR_NAME = ".hollowneedle"
LOG_FILE_NAME = "swatches.json"
LOG_SCHEMA_VERSION = 1

# Estimator assumptions, printed with every estimate so the number is auditable.
ROW_TO_STITCH_RATIO = 1.35
WASTAGE_PCT = 10.0
INCHES_PER_4IN_SPAN = 4.0
YARDS_PER_METER = 0.9144

MAX_LINE_WIDTH = 100
LABEL_WIDTH = 22


class CliError(Exception):
    """A user-facing problem: printed as `error: ...`, exit 1."""


class UsageError(CliError):
    """A malformed invocation: same message shape, exit 2."""


# --------------------------------------------------------------------------
# Reference tables (embedded literals: no sidecar files, no downloads)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class NeedleSize:
    """One gauge of needle, canonical in millimetres plus its US alias."""

    mm: float
    us_label: str | None

    @property
    def key(self) -> float:
        return round(self.mm, 2)

    @property
    def metric_text(self) -> str:
        return format_mm(self.mm)

    @property
    def us_text(self) -> str:
        return f"US {self.us_label}" if self.us_label else "-"


@dataclass(frozen=True)
class YarnWeight:
    """One yarn weight category: nominal gauge plus recommended needles."""

    name: str
    category: int
    label: str
    sts_min: float
    sts_max: float
    needle_min: float
    needle_max: float
    yards_per_stitch: float

    @property
    def caption(self) -> str:
        return f"{self.name} (category {self.category}: {self.label})"

    @property
    def gauge_text(self) -> str:
        return f"{self.sts_min:.1f}-{self.sts_max:.1f}"

    @property
    def needle_text(self) -> str:
        return f"{format_mm(self.needle_min)}-{format_mm(self.needle_max)}"


NEEDLES: tuple[NeedleSize, ...] = (
    NeedleSize(1.5, "000"),
    NeedleSize(1.75, "00"),
    NeedleSize(2.0, "0"),
    NeedleSize(2.25, "1"),
    NeedleSize(2.5, None),
    NeedleSize(2.75, "2"),
    NeedleSize(3.0, None),
    NeedleSize(3.25, "3"),
    NeedleSize(3.5, "4"),
    NeedleSize(3.75, "5"),
    NeedleSize(4.0, "6"),
    NeedleSize(4.5, "7"),
    NeedleSize(5.0, "8"),
    NeedleSize(5.5, "9"),
    NeedleSize(6.0, "10"),
    NeedleSize(6.5, "10.5"),
    NeedleSize(7.0, None),
    NeedleSize(7.5, None),
    NeedleSize(8.0, "11"),
    NeedleSize(9.0, "13"),
    NeedleSize(10.0, "15"),
    NeedleSize(12.0, "17"),
)

YARN_WEIGHTS: tuple[YarnWeight, ...] = (
    YarnWeight("lace", 0, "lace", 33.0, 40.0, 1.5, 2.5, 0.010),
    YarnWeight("fingering", 1, "super fine", 27.0, 32.0, 2.25, 3.25, 0.017),
    YarnWeight("sport", 2, "fine", 23.0, 26.0, 3.25, 4.0, 0.022),
    YarnWeight("dk", 3, "light", 21.0, 24.0, 3.75, 4.5, 0.028),
    YarnWeight("worsted", 4, "medium", 16.0, 20.0, 4.5, 5.5, 0.035),
    YarnWeight("bulky", 5, "bulky", 12.0, 15.0, 5.5, 8.0, 0.048),
    YarnWeight("super-bulky", 6, "super bulky", 7.0, 11.0, 8.0, 12.0, 0.070),
)

_WEIGHT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "lace": ("lace", "0"),
    "fingering": ("fingering", "super-fine", "super fine", "sock", "1"),
    "sport": ("sport", "fine", "baby", "2"),
    "dk": ("dk", "light", "light-worsted", "light worsted", "8-ply", "3"),
    "worsted": ("worsted", "medium", "aran", "4"),
    "bulky": ("bulky", "chunky", "5"),
    "super-bulky": ("super-bulky", "super bulky", "superbulky", "super-chunky", "6"),
}

_NUMERIC_TOKEN = re.compile(r"^\d+(?:\.\d+)?$")


def normalize_token(raw: str) -> str:
    """Lowercase, trim and unify separators so 'US 6', 'us6' and 'Us_6' agree."""
    return " ".join(raw.strip().lower().replace("_", "-").split())


def format_mm(value: float) -> str:
    """Render millimetres with at least one decimal: 4 -> '4.0', 2.75 -> '2.75'."""
    text = f"{value:.2f}".rstrip("0")
    if text.endswith("."):
        text += "0"
    return text


def format_number(value: float) -> str:
    """Trim trailing zeros for echoed input: 120.0 -> '120', 20.5 -> '20.5'."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _build_weight_aliases() -> dict[str, str]:
    aliases: dict[str, str] = {}
    for weight in YARN_WEIGHTS:
        for alias in _WEIGHT_SYNONYMS[weight.name]:
            aliases[normalize_token(alias)] = weight.name
            aliases[alias.replace(" ", "").replace("-", "")] = weight.name
    return aliases


_WEIGHT_ALIASES: dict[str, str] = _build_weight_aliases()
_NEEDLE_BY_MM: dict[float, NeedleSize] = {needle.key: needle for needle in NEEDLES}
_NEEDLE_BY_US: dict[str, NeedleSize] = {
    needle.us_label: needle for needle in NEEDLES if needle.us_label
}
_WEIGHT_BY_NAME: dict[str, YarnWeight] = {weight.name: weight for weight in YARN_WEIGHTS}


# --------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------


def needle_by_mm(value: float) -> NeedleSize | None:
    return _NEEDLE_BY_MM.get(round(value, 2))


def needle_by_us(label: str) -> NeedleSize | None:
    return _NEEDLE_BY_US.get(label.strip().lstrip("-"))


def yarn_weight_by_name(raw: str) -> YarnWeight | None:
    token = normalize_token(raw)
    name = _WEIGHT_ALIASES.get(token) or _WEIGHT_ALIASES.get(
        token.replace(" ", "").replace("-", "")
    )
    return _WEIGHT_BY_NAME.get(name) if name else None


def _float_or_none(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def parse_needle(raw: str) -> NeedleSize:
    """Resolve metric ('4.0', '4mm', '3.25') or US ('6', 'us6', 'US 6') notation.

    A bare integer is read as a US size when one exists (so '6' is 4.0 mm),
    otherwise as millimetres. A bare decimal is read as millimetres when the
    table has that metric size, otherwise as a US label ('10.5' is 6.5 mm).
    """
    token = normalize_token(raw).replace(" ", "")
    if not token:
        raise CliError(unknown_needle_message(raw))

    if token.startswith("us"):
        found = needle_by_us(token[2:])
        if found:
            return found
        raise CliError(unknown_needle_message(raw))

    if token.endswith("mm"):
        metric_value = _float_or_none(token[:-2])
        found = needle_by_mm(metric_value) if metric_value is not None else None
        if found:
            return found
        raise CliError(unknown_needle_message(raw))

    if "." in token:
        metric_value = _float_or_none(token)
        found = needle_by_mm(metric_value) if metric_value is not None else None
        if found:
            return found
        found = needle_by_us(token)
        if found:
            return found
        raise CliError(unknown_needle_message(raw))

    found = needle_by_us(token)
    if found:
        return found
    metric_value = _float_or_none(token)
    found = needle_by_mm(metric_value) if metric_value is not None else None
    if found:
        return found
    raise CliError(unknown_needle_message(raw))


def needle_ambiguity(raw: str) -> str | None:
    """Point out a bare number that is both a US size and a metric size.

    '6' is US 6 = 4.0 mm, while 6.0 mm is US 10. Saying so out loud is cheaper
    than letting a knitter act on the wrong needle.
    """
    token = normalize_token(raw).replace(" ", "")
    if not _NUMERIC_TOKEN.match(token):
        return None
    metric = needle_by_mm(float(token))
    us = needle_by_us(token)
    if metric is None or us is None or metric.mm == us.mm:
        return None
    return (
        f"note: '{raw}' read as US {us.us_label} ({us.metric_text} mm); "
        f"write '{metric.metric_text}mm' for the {metric.metric_text} mm needle."
    )


def parse_yarn_weight(raw: str) -> YarnWeight:
    weight = yarn_weight_by_name(raw)
    if weight is None:
        supported = ", ".join(entry.name for entry in YARN_WEIGHTS)
        raise CliError(
            f"unknown yarn weight: {raw}\n"
            f"supported yarn weights: {supported} (or category numbers 0-6)\n"
            f"hint: run `{PROG} matrix` to see every weight with its nominal gauge"
        )
    return weight


def unknown_needle_message(raw: str) -> str:
    metric_min = format_mm(min(needle.mm for needle in NEEDLES))
    metric_max = format_mm(max(needle.mm for needle in NEEDLES))
    us_labels = [needle.us_label for needle in NEEDLES if needle.us_label]
    return (
        f"unknown needle size: {raw}\n"
        f"supported metric sizes: {metric_min}-{metric_max} mm; "
        f"supported US sizes: {us_labels[0]}-{us_labels[-1]}\n"
        f"hint: write metric as `4.0` or `4mm`, US as `6` or `us6`; "
        f"run `{PROG} matrix` for the full table"
    )


def compatible_weights(needle: NeedleSize) -> tuple[YarnWeight, ...]:
    """Yarn weights whose recommended needle range contains this needle (inclusive)."""
    return tuple(
        weight
        for weight in YARN_WEIGHTS
        if weight.needle_min <= needle.mm <= weight.needle_max
    )


def needles_for_weight(weight: YarnWeight) -> tuple[NeedleSize, ...]:
    return tuple(
        needle
        for needle in NEEDLES
        if weight.needle_min <= needle.mm <= weight.needle_max
    )


def gauge_verdict(weight: YarnWeight, sts_per_4in: float) -> str:
    """On gauge when the measured tension sits inside the nominal range, inclusive."""
    low = weight.sts_min - 1e-9
    high = weight.sts_max + 1e-9
    return "on-gauge" if low <= sts_per_4in <= high else "off-gauge"


# --------------------------------------------------------------------------
# Rendering helpers
# --------------------------------------------------------------------------


def render_heading(title: str) -> list[str]:
    return [title.upper(), "-" * min(len(title), MAX_LINE_WIDTH)]


def render_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Aligned ASCII columns: the layout signature of this tool."""
    widths = [
        max([len(headers[index])] + [len(row[index]) for row in rows])
        for index in range(len(headers))
    ]
    lines = [
        ("  " + "  ".join(header.ljust(widths[i]) for i, header in enumerate(headers))).rstrip(),
        "  " + "  ".join("-" * width for width in widths),
    ]
    for row in rows:
        lines.append(
            ("  " + "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row))).rstrip()
        )
    return [text[:MAX_LINE_WIDTH] for text in lines]


def render_label(label: str, value: str, width: int = LABEL_WIDTH) -> str:
    return f"  {label:<{width}}{value}".rstrip()


def render_note(text: str) -> list[str]:
    """Wrap a prose line so no output line runs past 100 columns."""
    return textwrap.wrap(
        text,
        width=MAX_LINE_WIDTH,
        initial_indent="  ",
        subsequent_indent="  ",
        break_long_words=False,
        break_on_hyphens=False,
    )


def emit(lines: list[str]) -> None:
    print("\n".join(lines))


# --------------------------------------------------------------------------
# swatch log storage
# --------------------------------------------------------------------------


def data_dir() -> Path:
    override = os.environ.get("HOLLOWNEEDLE_HOME", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / DATA_DIR_NAME


def log_path() -> Path:
    return data_dir() / LOG_FILE_NAME


def log_display_path() -> str:
    """Show the real path, but keep the familiar ~ form when it applies."""
    path = log_path()
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def corrupt_log_message(path: Path, detail: str) -> str:
    return (
        f"cannot read swatch log: {path} ({detail})\n"
        f"hint: repair the JSON by hand, or delete that file to start a new log"
    )


def load_swatches() -> list[dict]:
    """Read the log. A missing file is an empty log; a corrupt file is an error."""
    path = log_path()
    if not path.exists():
        return []
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CliError(
            f"cannot read swatch log: {path} ({exc.strerror or exc})\n"
            f"hint: check the file permissions, or move the file aside to start a new log"
        ) from None
    if not raw.strip():
        raise CliError(corrupt_log_message(path, "the file is empty"))
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        detail = f"line {exc.lineno} column {exc.colno} is not valid JSON"
        raise CliError(corrupt_log_message(path, detail)) from None
    return _validate_log_payload(path, payload)


def _validate_log_payload(path: Path, payload: object) -> list[dict]:
    if not isinstance(payload, dict):
        raise CliError(corrupt_log_message(path, "expected a JSON object with a swatches list"))
    swatches = payload.get("swatches")
    if not isinstance(swatches, list):
        raise CliError(corrupt_log_message(path, "the swatches key is missing or is not a list"))
    validated: list[dict] = []
    for index, entry in enumerate(swatches, start=1):
        if not isinstance(entry, dict):
            raise CliError(corrupt_log_message(path, f"swatch {index} is not an object"))
        for field in ("id", "yarn_weight", "needle_mm", "stitches"):
            if field not in entry:
                raise CliError(corrupt_log_message(path, f"swatch {index} has no {field}"))
        for field in ("id", "needle_mm", "stitches", "measured_over_in"):
            if field in entry and amount_of(entry[field]) is None:
                raise CliError(
                    corrupt_log_message(path, f"swatch {index} has a non-numeric {field}")
                )
        validated.append(entry)
    return validated


def save_swatches(swatches: list[dict]) -> None:
    """Write the log atomically so an interrupted write never truncates it."""
    path = log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CliError(
            f"cannot create the data directory: {path.parent} ({exc.strerror or exc})\n"
            f"hint: make sure the directory is writable, or set HOLLOWNEEDLE_HOME"
        ) from None

    payload = {"version": LOG_SCHEMA_VERSION, "swatches": swatches}
    handle_fd, temp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".swatches-", suffix=".tmp"
    )
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except OSError as exc:
        Path(temp_name).unlink(missing_ok=True)
        raise CliError(
            f"cannot write swatch log: {path} ({exc.strerror or exc})\n"
            f"hint: make sure {path.parent} is writable, or set HOLLOWNEEDLE_HOME"
        ) from None


# --------------------------------------------------------------------------
# numeric validation
# --------------------------------------------------------------------------


def amount_of(raw: object) -> float | None:
    """Coerce a JSON value or a flag string to a float, or None when it is not one."""
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def require_positive(flag: str, raw: str | None) -> float:
    if raw is None:
        raise CliError(f"{flag} is required")
    if not str(raw).strip():
        raise CliError(f"{flag} must be a number (got an empty value)")
    value = amount_of(raw)
    if value is None:
        raise CliError(f"{flag} must be a number (got {raw!r})")
    if value <= 0:
        raise CliError(f"{flag} must be greater than zero (got {format_number(value)})")
    return value


def optional_positive(flag: str, raw: str | None) -> float | None:
    if raw is None or not str(raw).strip():
        return None
    value = amount_of(raw)
    if value is None:
        raise CliError(f"{flag} must be a number (got {raw!r})")
    if value <= 0:
        raise CliError(f"{flag} must be greater than zero (got {format_number(value)})")
    return value


def storable_number(value: float) -> float | int:
    """Keep whole counts as JSON integers, keep fractions as floats."""
    return int(value) if float(value).is_integer() else value


# --------------------------------------------------------------------------
# commands: matrix
# --------------------------------------------------------------------------


def cmd_matrix(args: argparse.Namespace) -> int:
    if args.needle is not None and args.weight is not None:
        raise UsageError(
            "matrix takes --needle or --weight, not both\n"
            f"usage: {PROG} matrix [--needle SIZE | --weight NAME]"
        )
    if args.needle is not None:
        return _matrix_for_needle(parse_needle(args.needle), needle_ambiguity(args.needle))
    if args.weight is not None:
        return _matrix_for_weight(parse_yarn_weight(args.weight))
    return _matrix_full()


def _matrix_for_needle(needle: NeedleSize, hint: str | None = None) -> int:
    weights = compatible_weights(needle)
    lines = render_heading(f"{PROG} / needle compatibility")
    lines.append("")
    lines.append(render_label("needle", f"{needle.metric_text} mm   ({needle.us_text})"))
    lines.append(render_label("compatible", ", ".join(weight.name for weight in weights)))
    lines.append("")
    lines.extend(
        render_table(
            ["yarn weight", "category", "nominal sts/4in", "needles (mm)", "needles (US)"],
            [
                [
                    weight.name,
                    f"{weight.category} {weight.label}",
                    weight.gauge_text,
                    weight.needle_text,
                    _us_range_text(weight),
                ]
                for weight in weights
            ],
        )
    )
    lines.append("")
    lines.extend(
        render_note(
            f"nominal sts/4in is the standard gauge range for that weight; "
            f"{needle.metric_text} mm sits inside its recommended needle range."
        )
    )
    if hint:
        lines.append("")
        lines.extend(render_note(hint))
    emit(lines)
    return EXIT_OK


def _matrix_for_weight(weight: YarnWeight) -> int:
    needles = needles_for_weight(weight)
    lines = render_heading(f"{PROG} / yarn weight compatibility")
    lines.append("")
    lines.append(render_label("yarn weight", weight.caption))
    lines.append(render_label("nominal gauge", f"{weight.gauge_text} sts / 4 in"))
    lines.append(render_label("recommended", f"{weight.needle_text} mm"))
    lines.append("")
    lines.extend(
        render_table(
            ["needle (mm)", "needle (US)", "also suits"],
            [
                [
                    f"{needle.metric_text} mm",
                    needle.us_text,
                    ", ".join(entry.name for entry in compatible_weights(needle)),
                ]
                for needle in needles
            ],
        )
    )
    lines.append("")
    lines.extend(
        render_note(f"{len(needles)} needle sizes are recommended for {weight.name}.")
    )
    emit(lines)
    return EXIT_OK


def _matrix_full() -> int:
    lines = render_heading(f"{PROG} / full needle and yarn weight matrix")
    lines.append("")
    lines.extend(
        render_table(
            ["needle (mm)", "needle (US)", "compatible yarn weights (nominal sts/4in)"],
            [
                [
                    f"{needle.metric_text} mm",
                    needle.us_text,
                    ", ".join(
                        f"{weight.name} ({weight.gauge_text})"
                        for weight in compatible_weights(needle)
                    ),
                ]
                for needle in NEEDLES
            ],
        )
    )
    lines.append("")
    lines.append("  yarn weights")
    lines.extend(
        render_table(
            ["category", "name", "nominal sts/4in", "recommended needles"],
            [
                [
                    f"{weight.category} {weight.label}",
                    weight.name,
                    weight.gauge_text,
                    f"{weight.needle_text} mm",
                ]
                for weight in YARN_WEIGHTS
            ],
        )
    )
    emit(lines)
    return EXIT_OK


def _us_range_text(weight: YarnWeight) -> str:
    labels = [needle.us_label for needle in needles_for_weight(weight) if needle.us_label]
    if not labels:
        return "-"
    if len(labels) == 1:
        return f"US {labels[0]}"
    return f"US {labels[0]} - {labels[-1]}"


# --------------------------------------------------------------------------
# commands: estimate
# --------------------------------------------------------------------------


def cmd_estimate(args: argparse.Namespace) -> int:
    weight = parse_yarn_weight(args.weight)
    gauge = require_positive("--gauge", args.gauge)
    cast_on = require_positive("--cast-on", args.cast_on)
    length_in = require_positive("--length", args.length)
    return _render_estimate(weight, gauge, cast_on, length_in)


def estimate_yards(
    weight: YarnWeight, gauge: float, cast_on: float, length_in: float
) -> tuple[float, float, float, float]:
    """Rows, stitches, yards and meters: the arithmetic of decision D7."""
    rows = length_in * (gauge * ROW_TO_STITCH_RATIO) / INCHES_PER_4IN_SPAN
    total_stitches = rows * cast_on
    yards = round(total_stitches * weight.yards_per_stitch * (1 + WASTAGE_PCT / 100), 1)
    meters = round(yards * YARDS_PER_METER, 1)
    return rows, total_stitches, yards, meters


def _render_estimate(
    weight: YarnWeight, gauge: float, cast_on: float, length_in: float
) -> int:
    rows, total_stitches, yards, meters = estimate_yards(weight, gauge, cast_on, length_in)

    lines = render_heading(f"{PROG} / yardage estimate")
    lines.append("")
    lines.append("  inputs")
    lines.append(render_label("yarn weight", weight.caption))
    lines.append(render_label("gauge", f"{gauge:.1f} sts / 4 in"))
    lines.append(render_label("cast-on", f"{format_number(cast_on)} stitches"))
    lines.append(render_label("length", f"{length_in:.1f} in"))
    lines.append("")
    lines.append("  worked out")
    lines.append(render_label("rows (estimated)", f"{rows:,.1f}"))
    lines.extend(
        render_note(
            f"one row per stitch column, so rows = {format_number(length_in)} in x "
            f"({format_mm(gauge)} sts/4in x {ROW_TO_STITCH_RATIO}) / 4"
        )
    )
    lines.append(render_label("stitches (est.)", f"{total_stitches:,.0f}"))
    lines.append(render_label("yarn per stitch", f"{weight.yards_per_stitch:.3f} yd"))
    lines.append("")
    lines.append("  estimate")
    lines.append(render_label("wastage allowance", f"{format_number(WASTAGE_PCT)}%"))
    lines.append(render_label("yarn needed", f"{yards:,.1f} yd"))
    lines.append(render_label("", f"{meters:,.1f} m"))
    if not weight.sts_min <= gauge <= weight.sts_max:
        lines.append("")
        lines.extend(
            render_note(
                f"note: {format_mm(gauge)} sts/4in is outside {weight.name}'s nominal "
                f"{weight.gauge_text} sts/4in; check the gauge before buying yarn."
            )
        )
    emit(lines)
    return EXIT_OK


# --------------------------------------------------------------------------
# commands: swatch add / list
# --------------------------------------------------------------------------


def cmd_swatch_add(args: argparse.Namespace) -> int:
    weight = parse_yarn_weight(args.weight)
    needle = parse_needle(args.needle)
    stitches = require_positive("--sts", args.sts)
    rows = optional_positive("--rows", args.rows)
    span = optional_positive("--over", args.over) or INCHES_PER_4IN_SPAN

    swatches = load_swatches()
    record = {
        "id": max((int(amount_of(entry["id"]) or 0) for entry in swatches), default=0) + 1,
        "created_at": datetime.now().replace(microsecond=0).isoformat(),
        "label": (args.label or "").strip(),
        "yarn_weight": weight.name,
        "needle_mm": needle.key,
        "stitches": storable_number(stitches),
        "rows": storable_number(rows) if rows is not None else None,
        "measured_over_in": span,
    }
    swatches.append(record)
    save_swatches(swatches)
    emit(_saved_swatch_lines(record, weight, needle))
    return EXIT_OK


def _saved_swatch_lines(record: dict, weight: YarnWeight, needle: NeedleSize) -> list[str]:
    sts_per_4in = sts_per_4in_of(record)
    counted = f"{format_number(record['stitches'])} sts"
    if record["rows"] is not None:
        counted += f" x {format_number(record['rows'])} rows"
    counted += f" over {format_number(record['measured_over_in'])} in"

    lines = render_heading(f"{PROG} / swatch saved")
    lines.append("")
    lines.append(render_label("saved swatch", f"#{record['id']}"))
    if record["label"]:
        lines.append(render_label("label", record["label"]))
    lines.append(render_label("yarn weight", weight.caption))
    lines.append(render_label("needle", f"{needle.metric_text} mm ({needle.us_text})"))
    lines.append(render_label("gauge", f"{sts_per_4in:.1f} sts / 4 in"))
    lines.append(render_label("counted", counted))
    lines.append(
        render_label(
            "verdict",
            f"{gauge_verdict(weight, sts_per_4in)} "
            f"({weight.name} nominal {weight.gauge_text} sts/4in)",
        )
    )
    lines.append(render_label("log", log_display_path()))
    return lines


def sts_per_4in_of(record: dict) -> float:
    span = amount_of(record.get("measured_over_in")) or INCHES_PER_4IN_SPAN
    return float(record["stitches"]) * INCHES_PER_4IN_SPAN / span


def cmd_swatch_list(_args: argparse.Namespace) -> int:
    swatches = load_swatches()
    if not swatches:
        emit(empty_log_lines())
        return EXIT_OK

    ordered = sorted(
        swatches,
        key=lambda entry: (str(entry.get("created_at", "")), amount_of(entry.get("id")) or 0),
        reverse=True,
    )
    rows = []
    for record in ordered:
        weight = _weight_for_record(record)
        sts_per_4in = sts_per_4in_of(record)
        rows.append(
            [
                str(record["id"]),
                _format_timestamp(str(record.get("created_at", ""))),
                weight.name,
                _needle_text_for_record(record),
                f"{sts_per_4in:.1f} sts/4in",
                weight.gauge_text,
                gauge_verdict(weight, sts_per_4in),
            ]
        )

    lines = render_heading(f"{PROG} / swatch log")
    lines.append("")
    lines.append(render_label("log", log_display_path()))
    lines.append(render_label("swatches", f"{len(ordered)} recorded (newest first)"))
    lines.append("")
    lines.extend(
        render_table(
            ["id", "added", "yarn weight", "needle", "gauge", "nominal", "verdict"],
            rows,
        )
    )
    lines.append("")
    lines.extend(
        render_note(
            "nominal is the yarn weight's standard sts/4in range; "
            "a gauge outside it is flagged off-gauge."
        )
    )
    emit(lines)
    return EXIT_OK


def empty_log_lines() -> list[str]:
    lines = render_heading(f"{PROG} / swatch log")
    lines.append("")
    lines.append("  No swatches recorded yet.")
    lines.append(render_label("log", log_display_path()))
    lines.append("")
    lines.append("  record your first swatch with:")
    lines.append(f"    {PROG} swatch add --weight dk --needle 4.0 --sts 22 --rows 30")
    return lines


def _weight_for_record(record: dict) -> YarnWeight:
    weight = yarn_weight_by_name(str(record.get("yarn_weight", "")))
    if weight is None:
        supported = ", ".join(entry.name for entry in YARN_WEIGHTS)
        raise CliError(
            f"unknown yarn weight in swatch #{record.get('id')}: {record.get('yarn_weight')}\n"
            f"supported yarn weights: {supported}\n"
            f"hint: the log is at {log_path()}; edit that entry or delete the file"
        )
    return weight


def _needle_text_for_record(record: dict) -> str:
    millimetres = amount_of(record["needle_mm"])
    if millimetres is None:
        return "-"
    needle = needle_by_mm(millimetres)
    if needle is None:
        return f"{format_mm(millimetres)} mm"
    return f"{needle.metric_text} mm ({needle.us_text})"


def _format_timestamp(raw: str) -> str:
    try:
        return datetime.fromisoformat(raw).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return raw[:16] if raw else "-"


# --------------------------------------------------------------------------
# welcome / help / argument parsing
# --------------------------------------------------------------------------

USAGE_LINE = (
    f"usage: {PROG} {{matrix,estimate,swatch}} ...  "
    f"({PROG} --help for the full list)"
)


def log_summary_lines() -> list[str]:
    """One line about the stored log, so the welcome screen reflects real data."""
    try:
        swatches = load_swatches()
    except CliError:
        return render_note(
            f"log: {log_display_path()} cannot be read -- run `{PROG} swatch list` for the fix hint"
        )
    if not swatches:
        return render_note(
            f"swatch log: empty -- record one with `{PROG} swatch add --weight dk "
            f"--needle 4.0 --sts 22`"
        )
    return render_note(
        f"swatch log: {len(swatches)} saved at {log_display_path()} "
        f"-- `{PROG} swatch list` shows them newest first"
    )


def render_welcome() -> str:
    lines = render_heading(f"{PROG} {VERSION}")
    lines.append("")
    lines.append("  Needle gauge, yarn weight and swatch tension, offline.")
    lines.append("")
    lines.append("  commands")
    lines.append(render_label("matrix", "needles <-> yarn weights; no flags prints the full table"))
    lines.append(render_label("estimate", "cast-on yardage in yards and meters"))
    lines.append(render_label("swatch", "record a swatch (add) or review the log (list)"))
    lines.append("")
    lines.append("  try it")
    lines.append(f"    {PROG} matrix --needle 4.0")
    lines.append(f"    {PROG} estimate --weight worsted --gauge 20 --cast-on 120 --length 24")
    lines.append(f"    {PROG} swatch add --weight dk --needle 4.0 --sts 22 --rows 30")
    lines.append(f"    {PROG} swatch list")
    lines.append("")
    lines.extend(log_summary_lines())
    lines.append("")
    lines.append(f"  run `{PROG} --help` for every flag and the 0/1/2 exit-code contract.")
    return "\n".join(lines)


def _epilog() -> str:
    return (
        "examples:\n"
        f"  {PROG} matrix --needle 4.0\n"
        f"  {PROG} matrix --needle 6\n"
        f"  {PROG} matrix --weight worsted\n"
        f"  {PROG} matrix\n"
        f"  {PROG} estimate --weight worsted --gauge 20 --cast-on 120 --length 24\n"
        f"  {PROG} swatch add --weight dk --needle 4.0 --sts 22 --rows 30 --over 4\n"
        f"  {PROG} swatch list\n"
        "\n"
        "exit codes:\n"
        "  0  success\n"
        "  1  user or input error (unknown size, bad number, corrupt data file)\n"
        "  2  usage error (unknown flag or missing subcommand)\n"
        "\n"
        "data file:\n"
        f"  ~/{DATA_DIR_NAME}/{LOG_FILE_NAME} "
        "(override the directory with HOLLOWNEEDLE_HOME)\n"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "Needle gauge to yarn weight compatibility, cast-on yardage\n"
            "estimates and a swatch tension log. Offline, standard library only."
        ),
        epilog=_epilog(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {VERSION}")
    subparsers = parser.add_subparsers(dest="command", metavar="{matrix,estimate,swatch}")

    matrix = subparsers.add_parser(
        "matrix",
        help="needle <-> yarn weight compatibility",
        description=(
            "Look up the yarn weights that suit a needle, or the needles\n"
            "that suit a yarn weight. With no flags the full matrix is printed."
        ),
        epilog=(
            "notation:\n"
            "  metric  4.0, 3.25, 4mm      US  6, us6, 'US 6', 00, 000\n"
            "  a bare integer is a US size when one exists ('6' is 4.0 mm); a bare\n"
            "  decimal is millimetres when that metric size exists ('10.5' is US 10.5)\n"
            "\nexit codes: 0 success, 1 user error, 2 usage error\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    matrix.add_argument("--needle", metavar="SIZE", help="needle size, metric (4.0) or US (6)")
    matrix.add_argument("--weight", metavar="NAME", help="yarn weight name or category (0-6)")
    matrix.set_defaults(handler=cmd_matrix)

    estimate = subparsers.add_parser(
        "estimate",
        help="estimate yards and meters from a cast-on plan",
        description=(
            "Estimate the yarn a cast-on plan needs. Every input is echoed\n"
            "back and the wastage allowance is stated so the number is auditable."
        ),
        epilog=(
            "assumptions:\n"
            f"  rows = length x (gauge x {ROW_TO_STITCH_RATIO}) / 4, one stitch per row column,\n"
            f"  {format_number(WASTAGE_PCT)}% wastage added, meters = yards x {YARDS_PER_METER}\n"
            "\nexit codes: 0 success, 1 user error, 2 usage error\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    estimate.add_argument("--weight", metavar="NAME", help="yarn weight name or category (0-6)")
    estimate.add_argument("--gauge", metavar="STS", help="stitch gauge per 4 inches")
    estimate.add_argument(
        "--cast-on", metavar="STS", dest="cast_on", help="cast-on stitch count"
    )
    estimate.add_argument("--length", metavar="INCHES", help="finished length in inches")
    estimate.set_defaults(handler=cmd_estimate)

    swatch = subparsers.add_parser(
        "swatch",
        help="record a swatch (add) or review the log (list)",
        description=(
            "An append-only swatch tension log at\n"
            f"~/{DATA_DIR_NAME}/{LOG_FILE_NAME}."
        ),
        epilog=(
            "examples:\n"
            f"  {PROG} swatch add --weight dk --needle 4.0 --sts 22 --rows 30 --over 4\n"
            f"  {PROG} swatch list\n"
            "\nexit codes: 0 success, 1 user error, 2 usage error\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    swatch_sub = swatch.add_subparsers(dest="swatch_command", metavar="{add,list}")

    add = swatch_sub.add_parser(
        "add",
        help="record a swatch",
        description=(
            "Record one gauge swatch. It is appended to the log with the next id\n"
            "and its on-gauge or off-gauge verdict is printed."
        ),
        epilog="exit codes: 0 success, 1 user error, 2 usage error\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add.add_argument("--weight", metavar="NAME", help="yarn weight name or category (0-6)")
    add.add_argument("--needle", metavar="SIZE", help="needle size, metric (4.0) or US (6)")
    add.add_argument("--sts", metavar="N", help="stitches counted in the measured span")
    add.add_argument("--rows", metavar="N", help="rows counted in the measured span (optional)")
    add.add_argument(
        "--over", metavar="INCHES", help="inches the stitches were measured over (default 4)"
    )
    add.add_argument("--label", metavar="TEXT", help="free-text label for the swatch")
    add.set_defaults(handler=cmd_swatch_add)

    listing = swatch_sub.add_parser(
        "list",
        help="print the swatch log, newest first",
        description=(
            "Print saved swatches newest first with their gauge and an\n"
            "on-gauge or off-gauge verdict."
        ),
        epilog="exit codes: 0 success, 1 user error, 2 usage error\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    listing.set_defaults(handler=cmd_swatch_list)
    return parser


def _cmd_help(rest: list[str]) -> int:
    parser = build_parser()
    if not rest:
        parser.print_help()
        return EXIT_OK
    target = rest[0]
    if target in ("matrix", "estimate", "swatch"):
        parser.parse_args([target, "--help"])
    raise CliError(f"unknown command: {target}\n{USAGE_LINE}")


def _dispatch(argv: list[str]) -> int:
    if not argv:
        print(render_welcome())
        return EXIT_OK

    head = argv[0]
    if head in ("-h", "--help", "help"):
        return _cmd_help(argv[1:])
    if head.startswith("-"):
        # --version and any other global flag is argparse's job (exit 2 on bad input).
        build_parser().parse_args(argv)
        print(render_welcome())
        return EXIT_OK
    if head not in ("matrix", "estimate", "swatch"):
        raise CliError(f"unknown command: {head}\n{USAGE_LINE}")

    args = build_parser().parse_args(argv)
    if args.command == "swatch" and not getattr(args, "swatch_command", None):
        raise UsageError(
            f"swatch needs a subcommand: add or list\nusage: {PROG} swatch {{add,list}} ..."
        )
    handler = getattr(args, "handler", None)
    if handler is None:
        raise UsageError(f"unknown command: {head}\n{USAGE_LINE}")
    return handler(args)


def main(argv: list[str] | None = None) -> int:
    """Entry point. Every failure leaves as one line and an exit code, never a traceback."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    command = raw_argv[0] if raw_argv else PROG
    try:
        return _dispatch(raw_argv)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USER
    except KeyboardInterrupt:
        print(f"error: {command} interrupted", file=sys.stderr)
        return EXIT_USER
    except BrokenPipeError:
        # The reader closed the pipe (e.g. `| head`); that is not a failure of ours.
        return EXIT_OK
    except OSError as exc:
        print(f"error: {command} failed: {exc.strerror or exc}", file=sys.stderr)
        return EXIT_USER
    except (ValueError, TypeError, KeyError) as exc:
        print(f"error: {command} failed: {exc}", file=sys.stderr)
        return EXIT_USER
    except Exception as exc:  # boundary of last resort: one line, never a traceback
        print(f"error: {command} failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_USER


if __name__ == "__main__":
    sys.exit(main())
