#!/usr/bin/env bash
# Build paper/paper.pdf from the pinned source CSVs.
# Usage: bash paper/build.sh
#   1. checks every input CSV against paper/INPUTS.csv by SHA-256 (inputs.py; refresh with `python3 paper/inputs.py --write`);
#   2. make_numbers.py writes numbers.tex and tables/*.tex; make_figures.py writes figures/*.pdf and the README
#      figure figures/fig1_components.png, whose SHA-256 is checked against figures/fig1_components.png.sha256;
#   3. latexmk compiles paper.tex; fails on undefined references/citations, Overfull boxes or floats too large for the page.
#   Logs go to $LOGDIR (default: a fresh temporary directory); LaTeX auxiliary files are removed.
#   The source CSVs live in results/ (not versioned): run `sh run_all.sh` first to regenerate them from a clean clone.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
logdir="${LOGDIR:-$(mktemp -d)}"
mkdir -p "$logdir"
logdir="$(cd "$logdir" && pwd)"
if [ "$#" -ge 1 ]; then echo "paper/build.sh takes no arguments" >&2; exit 2; fi
cd "$here"
PY="${PYTHON:-python3}"
"$PY" - <<'PY'
import sys
sys.path.insert(0, ".")
import inputs
bad = [k for k in inputs.INPUTS if not inputs.path(k).exists() or inputs.sha(inputs.path(k)) != inputs.pins().get(k, {}).get("sha256")]
if bad:
    sys.exit("inputs differ from INPUTS.csv (or are missing): " + ", ".join(bad))
print(f"INPUTS.csv: {len(inputs.INPUTS)} files match their SHA-256")
PY
"$PY" make_numbers.py
"$PY" make_figures.py
# the README figure: report whether this build reproduced the pinned PNG (another matplotlib or font version can differ)
if (cd figures && shasum -a 256 -c fig1_components.png.sha256 > /dev/null 2>&1); then
  echo "figures/fig1_components.png: OK (matches its SHA-256 pin)"
else
  echo "figures/fig1_components.png: DIFFERS from figures/fig1_components.png.sha256 (README figure not reproduced byte for byte)" >&2
fi
latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex > "$logdir/paper.latexmk.log" 2>&1 || {
  echo "LaTeX build failed; see $logdir/paper.latexmk.log and $here/paper.log" >&2; exit 1; }
cp paper.log "$logdir/paper.log"
if grep -Ei "undefined|Overfull|Float too large" paper.log > /dev/null; then
  echo "Undefined references/citations, Overfull boxes or floats too large for the page in paper.log (copy: $logdir/paper.log)" >&2; exit 1; fi
latexmk -c paper.tex > /dev/null 2>&1; rm -f paper.bbl paper.run.xml
echo "Built $here/paper.pdf ($(grep -o 'Output written.*' "$logdir/paper.log" | head -1)); logs: $logdir"
