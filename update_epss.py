#!/usr/bin/env python3
"""Fetch the latest EPSS scores and refresh the history, chart and README.

Standard library only. See README.md for the files this writes.
"""

import argparse
import csv
import gzip
import io
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

SOURCE_URL = "https://epss.empiricalsecurity.com/epss_scores-current.csv.gz"

SCORES_FILE = "epss_scores-current.csv"
HISTORY_FILE = "epss_history.csv"
CHART_FILE = "assets/epss-history.svg"
JSON_FILE = "epss_scores-current.json"

HEADER_PATTERN = re.compile(r"#model_version:([^,]+),score_date:(\d{4}-\d{2}-\d{2})")
COLUMNS = ["cve", "epss", "percentile"]
THRESHOLDS = (0.1, 0.5, 0.9)
HISTORY_COLUMNS = ["date", "model_version", "cves", *(f"epss_ge_{t}" for t in THRESHOLDS)]

# A sudden drop below this share of the previous day means a truncated download.
MIN_RETAINED = 0.9

# The chart paints its own background, so it stays readable on any page theme.
CHART_COLORS = {
    "background": "#0d1117", "border": "#30363d", "grid": "#262c36",
    "text": "#f0f6fc", "muted": "#9da7b3", "line": "#338ced",
}


# --- Reading -----------------------------------------------------------------

def read_source(source):
    """Return the uncompressed CSV bytes from an http(s) URL or a local path."""
    if source.startswith(("https://", "http://")):
        with urllib.request.urlopen(source, timeout=60) as response:
            data = response.read()
    else:
        data = Path(source).read_bytes()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def parse_scores(data):
    """Return (model version, score date, {cve: epss}) from an EPSS CSV."""
    header, _, body = data.decode("utf-8").partition("\n")
    match = HEADER_PATTERN.match(header)
    if not match:
        raise ValueError(f"unexpected EPSS header: {header[:80]!r}")
    reader = csv.reader(io.StringIO(body))
    if next(reader, None) != COLUMNS:
        raise ValueError(f"unexpected EPSS columns, wanted {','.join(COLUMNS)}")
    return match[1], match[2], {cve: float(epss) for cve, epss, _ in reader}


def summarize(model_version, score_date, scores):
    row = {"date": score_date, "model_version": model_version, "cves": str(len(scores))}
    for threshold in THRESHOLDS:
        row[f"epss_ge_{threshold}"] = str(sum(s >= threshold for s in scores.values()))
    return row


def load_history(path):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["date"]: row for row in csv.DictReader(handle)}


# --- Rendering ---------------------------------------------------------------

def render_chart(history):
    """Render the count of CVEs scored 0.5 or higher as a standalone SVG."""
    colors = CHART_COLORS
    width, height, left, right, top, bottom = 880, 340, 68, 72, 88, 44
    plot_width, plot_height = width - left - right, height - top - bottom
    baseline = top + plot_height
    days = [date.fromisoformat(row["date"]) for row in history]
    values = [int(row["epss_ge_0.5"]) for row in history]
    span = max((days[-1] - days[0]).days, 1)
    step = next(s for s in (10, 50, 100, 500, 1000, 2000, 5000, 10000, 50000)
                if s * 5 >= max(values))
    ceiling = max(step * -(-max(values) // step), step)
    title = "CVEs with an EPSS score of 0.5 or higher, by day"

    def x_of(day):
        return left + plot_width * (day - days[0]).days / span

    def y_of(value):
        return baseline - plot_height * value / ceiling

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        'aria-labelledby="title" font-family="system-ui,-apple-system,Segoe UI,sans-serif" '
        'font-size="12">',
        f'<title id="title">{title}</title>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" '
        f'fill="{colors["background"]}" stroke="{colors["border"]}"/>',
        f'<text x="24" y="36" font-size="15" font-weight="600" fill="{colors["text"]}">'
        f"{title}</text>",
    ]
    for value in range(0, ceiling + 1, step):
        y = y_of(value)
        svg.append(f'<path d="M{left} {y:.1f}H{width - right}" stroke="{colors["grid"]}"/>')
        svg.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" '
                   f'fill="{colors["muted"]}">{value:,}</text>')
    for year in range(days[0].year + 1, days[-1].year + 1):
        svg.append(f'<text x="{x_of(date(year, 1, 1)):.1f}" y="{baseline + 20}" '
                   f'text-anchor="middle" fill="{colors["muted"]}">{year}</text>')
    for before, row, day in zip(history, history[1:], days[1:]):
        if row["model_version"] != before["model_version"]:
            x = x_of(day)
            svg.append(f'<path d="M{x:.1f} {top - 8}V{baseline}" stroke="{colors["muted"]}" '
                       'stroke-width="1.5" stroke-dasharray="6 4"/>')
            svg.append(f'<text x="{x:.1f}" y="{top - 14}" text-anchor="middle" '
                       f'fill="{colors["muted"]}">model {row["model_version"]}</text>')
    points = " ".join(f"{x_of(d):.1f},{y_of(v):.1f}" for d, v in zip(days, values))
    x, y = x_of(days[-1]), y_of(values[-1])
    svg += [
        f'<polyline points="{points}" fill="none" stroke="{colors["line"]}" stroke-width="2" '
        'stroke-linejoin="round"/>',
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{colors["line"]}"/>',
        f'<text x="{x + 10:.1f}" y="{y + 4:.1f}" font-weight="600" '
        f'fill="{colors["text"]}">{values[-1]:,}</text>',
        "</svg>",
    ]
    return "\n".join(svg) + "\n"


def render_summary(row):
    return "\n".join([
        "| Score date | CVEs scored | EPSS ≥ 0.5 | EPSS ≥ 0.9 | Model |",
        "|:---:|:---:|:---:|:---:|:---:|",
        f"| **{row['date']}** | **{int(row['cves']):,}** | **{int(row['epss_ge_0.5']):,}** "
        f"| **{int(row['epss_ge_0.9']):,}** | **{row['model_version']}** |",
    ])


def render_rises(before, after, limit=10):
    """List the largest score increases between two (model, date, scores) tuples."""
    old_model, old_date, old_scores = before
    model, score_date, scores = after
    if model != old_model:
        return (f"The model changed from {old_model} to {model} on {score_date}, "
                "so the scores of the two days are not comparable.")
    rises = sorted(
        ((score - old_scores[cve], cve) for cve, score in scores.items()
         if score > old_scores.get(cve, score)),
        reverse=True,
    )[:limit]
    lines = [f"From {old_date} to {score_date}:", "",
             "| CVE | Before | After | Change |", "|---|---:|---:|---:|"]
    for change, cve in rises:
        lines.append(f"| [{cve}](https://nvd.nist.gov/vuln/detail/{cve}) "
                     f"| {old_scores[cve]:.3f} | {scores[cve]:.3f} | +{change:.3f} |")
    return "\n".join(lines)


def replace_section(text, name, body):
    """Replace what sits between <!-- name:start --> and <!-- name:end -->."""
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    before, found_start, rest = text.partition(start)
    _, found_end, after = rest.partition(end)
    if not (found_start and found_end):
        raise ValueError(f"README.md is missing the {name} markers")
    return f"{before}{start}\n{body}\n{end}{after}"


# --- Writing -----------------------------------------------------------------

def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_history(path, rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, HISTORY_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    write_text(path, buffer.getvalue())


def render_json(data):
    """Return the scores of an EPSS CSV as JSON, with one CVE per line."""
    model_version, score_date, _ = parse_scores(data)
    rows = csv.reader(io.StringIO(data.decode("utf-8")))
    cves = [f'"{row[0]}": {{"epss": {float(row[1])}, "percentile": {float(row[2])}}}'
            for row in rows if row[0].startswith("CVE-")]
    metadata = json.dumps({
        "score_date": score_date,
        "model_version": model_version,
        "source": "FIRST EPSS",
        "source_url": SOURCE_URL,
        "total_cves": len(cves),
    })
    return f'{{"metadata": {metadata},\n"cves": {{\n' + ",\n".join(cves) + "\n}}\n"


def write_release(directory, data):
    """Write the JSON release files and the release tag for their score date."""
    text = render_json(data)
    write_text(directory / JSON_FILE, text)
    (directory / f"{JSON_FILE}.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    write_text(directory / "TAG", f"scores-{parse_scores(data)[1]}")


def check_scores(before, after, force):
    if not after[2]:
        raise ValueError("the EPSS file has no scores")
    if before is None:
        return
    if after[1] < before[1]:
        raise ValueError(f"source is from {after[1]}, older than the published {before[1]}")
    if not force and len(after[2]) < len(before[2]) * MIN_RETAINED:
        raise ValueError(
            f"source has {len(after[2])} CVEs, previous day had {len(before[2])}; "
            "refusing to publish (use --force to override)"
        )


def update(root, data, force=False):
    """Refresh the files under root. Return True when there are new scores."""
    scores_path = root / SCORES_FILE
    previous = scores_path.read_bytes() if scores_path.exists() else None
    if data == previous:
        print("no new scores")
        return False

    after = parse_scores(data)
    before = parse_scores(previous) if previous else None
    check_scores(before, after, force)

    history = load_history(root / HISTORY_FILE)
    history[after[1]] = summarize(*after)
    rows = [history[day] for day in sorted(history)]

    readme = root / "README.md"
    if readme.exists():
        text = replace_section(readme.read_text(encoding="utf-8"), "summary",
                               render_summary(rows[-1]))
        # A corrected file for the same day keeps the comparison already shown.
        if before and before[1] < after[1]:
            text = replace_section(text, "rises", render_rises(before, after))
        write_text(readme, text)
    write_history(root / HISTORY_FILE, rows)
    write_text(root / CHART_FILE, render_chart(rows))
    # The published file is a byte-for-byte copy of the source.
    scores_path.write_bytes(data)
    print(f"{len(after[2])} CVEs scored on {after[1]} with model {after[0]}")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=SOURCE_URL, help="EPSS CSV URL or local path")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent,
                        help="directory to update (default: this repository)")
    parser.add_argument("--dist", type=Path, help="also write the JSON release files here")
    parser.add_argument("--force", action="store_true",
                        help="publish even if the source shrank sharply")
    args = parser.parse_args(argv)
    try:
        update(args.root, read_source(args.source), args.force)
        published = (args.root / SCORES_FILE).read_bytes()
        write_text(args.root / JSON_FILE, render_json(published))
        if args.dist:
            write_release(args.dist, published)
    except (OSError, EOFError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
