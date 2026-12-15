#!/bin/sh
# Regenerate every source CSV of the paper (results/) from the official inputs and check them
# against the SHA-256 pins in paper/INPUTS.csv.
# Usage: sh run_all.sh          then: bash paper/build.sh   (numbers, tables, figures and paper.pdf)
# 0. First: python3 data/download.py --from <folder> (the two BCP workbooks that are not redistributed).
# 1. Checks the input files in data/raw/ against config/sources.csv (DATA_SOURCES.md); if one is
#    missing or differs, the run stops.
# 2. Builds data/derived/*.csv from the BCP workbooks in data/raw/ (checked against
#    config/derived.csv).
# 3. Runs the analysis scripts; outputs go to results/.
# 4. Fails unless all files pinned in paper/INPUTS.csv match their SHA-256.
set -eu
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
# The bank extracts cached in results/banks/cache/ are rebuilt from the checked workbooks on every
# run; KEEP_CACHE=1 reuses them (faster, for development only).
if [ "${KEEP_CACHE:-0}" != 1 ]; then
  "$PY" -c "import pathlib; [p.unlink() for p in pathlib.Path('results/banks/cache').glob('*.csv')]"
fi
"$PY" src/build_inputs.py --verify-sources
"$PY" src/build_inputs.py
"$PY" src/sign_changes.py
"$PY" src/conventions.py
"$PY" src/frozen_fx.py
"$PY" src/sample_windows.py
"$PY" src/window_checks.py
"$PY" src/audit_1996_2002.py --explicados=1997-07,2002-06
"$PY" src/imf_validation.py
"$PY" src/imf_validation_pre2017.py
"$PY" src/banks/run_banks.py
"$PY" src/banks/divergence_exclusions.py
"$PY" src/banks/divergence_s_exclusions.py
"$PY" src/banks/divergence_joint.py
"$PY" src/banks/share_centered.py
"$PY" src/banks/share_centered_exclusions.py
"$PY" src/banks/bridge_sectors.py
"$PY" src/banks/divergence_margin.py
"$PY" src/tabulations.py
"$PY" src/tabulations.py --banks-proforma
"$PY" src/ratio_subperiods.py
"$PY" - <<'PY'
import sys
sys.path.insert(0, "paper")
import inputs
pins = inputs.pins()
bad = [k for k in inputs.INPUTS
       if not inputs.path(k).exists() or inputs.sha(inputs.path(k)) != pins[k]["sha256"]]
for k in inputs.INPUTS:
    print(("DIFFERS " if k in bad else "OK      ") + inputs.INPUTS[k])
if bad:
    sys.exit(f"{len(bad)} of {len(inputs.INPUTS)} files differ from paper/INPUTS.csv")
print(f"all {len(inputs.INPUTS)} pinned files match paper/INPUTS.csv")
PY
