<div align="center">

# epss-data-history

**Daily EPSS scores for every CVE, with the history since May 2023.**

[![Scrape latest EPSS Data](https://github.com/dogasantos/epss-data-history/actions/workflows/scrape.yml/badge.svg)](https://github.com/dogasantos/epss-data-history/actions/workflows/scrape.yml)
[![Data: FIRST EPSS](https://img.shields.io/badge/data-FIRST%20EPSS-blue)](https://www.first.org/epss/)

[Quick start](#quick-start) · [Files](#files) · [Past scores](#past-scores) · [Biggest rises](#biggest-rises) · [Credits](#credits)

</div>

<!-- summary:start -->
| Score date | CVEs scored | EPSS ≥ 0.5 | EPSS ≥ 0.9 | Model |
|:---:|:---:|:---:|:---:|:---:|
| **2026-12-25** | **434,330** | **4,508** | **873** | **v2026.06.15** |
<!-- summary:end -->

<img alt="Line chart of the number of CVEs with an EPSS score of 0.5 or higher, by day. The counts are in epss_history.csv." src="assets/epss-history.svg" width="100%">

[EPSS](https://www.first.org/epss/) estimates the probability that a CVE will be exploited in the next 30 days. A GitHub Action fetches the new scores every day, about an hour after they come out, and commits them here.

The dashed lines in the chart mark model changes. A new model rescores every CVE, so compare scores only within the same model version.

## Quick start

Get the score of one CVE:

```bash
curl -s https://raw.githubusercontent.com/dogasantos/epss-data-history/main/epss_scores-current.csv |
  grep '^CVE-2021-44228,'
```

From Python, with no dependencies:

```python
import csv
from urllib.request import urlopen

URL = "https://raw.githubusercontent.com/dogasantos/epss-data-history/main/epss_scores-current.csv"
lines = urlopen(URL).read().decode().splitlines()
scores = {row["cve"]: float(row["epss"]) for row in csv.DictReader(lines[1:])}

print(scores["CVE-2021-44228"])
```

The same scores in JSON:

```bash
curl -sLO https://raw.githubusercontent.com/dogasantos/epss-data-history/main/epss_scores-current.json
jq '.cves["CVE-2021-44228"]' epss_scores-current.json
```

> [!TIP]
> The full git history is over 2 GB. If you clone, use `git clone --depth 1`.

## Files

| File | Content |
|---|---|
| [`epss_scores-current.csv`](epss_scores-current.csv) | Latest scores, an exact copy of the official file |
| [`epss_scores-current.json`](epss_scores-current.json) | The same scores in JSON. Also attached to a [release](https://github.com/dogasantos/epss-data-history/releases/latest) for each score date, with a smaller [`.json.gz`](https://github.com/dogasantos/epss-data-history/releases/latest/download/epss_scores-current.json.gz) |
| [`epss_history.csv`](epss_history.csv) | One row per day with the number of CVEs scored and how many reach 0.1, 0.5 and 0.9. 2024-12-01 is missing at the source |

The first line of `epss_scores-current.csv` is a comment with the model version and score date. The columns come next:

```csv
#model_version:v2026.06.15,score_date:2026-12-22T12:00:22Z
cve,epss,percentile
```

The JSON file has the same scores, keyed by CVE:

```json
{
  "metadata": {
    "score_date": "2026-12-22",
    "model_version": "v2026.06.15",
    "source": "FIRST EPSS",
    "source_url": "https://epss.empiricalsecurity.com/epss_scores-current.csv.gz",
    "total_cves": 432111
  },
  "cves": {
    "CVE-1999-0001": { "epss": 0.04753, "percentile": 0.92332 }
  }
}
```

`epss` is the probability from 0 to 1. `percentile` is the share of CVEs with the same score or a lower one.

## Past scores

Each daily commit has the full score file of that day. In a full clone, this prints the score of a CVE on a given date:

```bash
commit=$(git log -1 --format=%H --until=2024-06-01T23:59:59Z -- epss_scores-current.csv)
git show "${commit}:epss_scores-current.csv" | grep '^CVE-2021-44228,'
```

Until December 2026 the job ran at midnight UTC, so those commits can hold the scores of the day before. The first line of the file has the exact date.

Without a clone, use the official sources. They have [one file per day](https://epss.empiricalsecurity.com/epss_scores-2024-06-01.csv.gz) and an [API](https://api.first.org/epss/):

```bash
curl -s 'https://api.first.org/data/v1/epss?cve=CVE-2021-44228&date=2024-06-01'
```

## Biggest rises

<!-- rises:start -->
From 2026-12-24 to 2026-12-25:

| CVE | Before | After | Change |
|---|---:|---:|---:|
| [CVE-2026-141275](https://nvd.nist.gov/vuln/detail/CVE-2026-141275) | 0.043 | 0.167 | +0.124 |
| [CVE-2026-151084](https://nvd.nist.gov/vuln/detail/CVE-2026-151084) | 0.012 | 0.113 | +0.101 |
| [CVE-2018-19458](https://nvd.nist.gov/vuln/detail/CVE-2018-19458) | 0.329 | 0.422 | +0.094 |
| [CVE-2026-142393](https://nvd.nist.gov/vuln/detail/CVE-2026-142393) | 0.033 | 0.122 | +0.089 |
| [CVE-2026-155101](https://nvd.nist.gov/vuln/detail/CVE-2026-155101) | 0.005 | 0.088 | +0.083 |
| [CVE-2026-125615](https://nvd.nist.gov/vuln/detail/CVE-2026-125615) | 0.746 | 0.825 | +0.078 |
| [CVE-2026-129182](https://nvd.nist.gov/vuln/detail/CVE-2026-129182) | 0.240 | 0.312 | +0.073 |
| [CVE-2026-131524](https://nvd.nist.gov/vuln/detail/CVE-2026-131524) | 0.098 | 0.155 | +0.056 |
| [CVE-2024-6842](https://nvd.nist.gov/vuln/detail/CVE-2024-6842) | 0.365 | 0.415 | +0.050 |
| [CVE-2026-151754](https://nvd.nist.gov/vuln/detail/CVE-2026-151754) | 0.028 | 0.073 | +0.045 |
<!-- rises:end -->

## Run it yourself

You need Python 3.10 or later. There is nothing to install.

```bash
git clone --depth 1 https://github.com/dogasantos/epss-data-history.git
cd epss-data-history
python3 update_epss.py
```

The script stops without writing when the source is malformed, older than the published file, or has lost more than 10% of its CVEs. `--force` skips the last check.

Run the tests with `python3 -m unittest discover tests`.

## Credits

This repository is a fork of [lodestonesecurity/epss-data-history](https://github.com/lodestonesecurity/epss-data-history), started in May 2023 by Mat Davey and Andy Jones. The idea and the original scraper are theirs.

The [EPSS Special Interest Group](https://www.first.org/epss/) at FIRST maintains EPSS, and [Empirical Security](https://www.empiricalsecurity.com/) generates the scores. This project is independent of both. If you publish work based on the scores, credit EPSS and link to [first.org/epss](https://www.first.org/epss/).
