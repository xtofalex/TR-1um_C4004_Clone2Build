#!/bin/sh
# Reuse the latest source builds installed under tools/ for this retest.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PYTHONPATH="$here/tools/kepler-formal/build/src/bin:$here/tools/kepler-formal/thirdparty/naja/src/najaeda:$here/tools/naja-schematic-latest/python"
export NAJA_SCHEMATIC_RENDER="$here/tools/naja-schematic-latest/build-render/naja-schematic-render"
if [ "${1:-}" != "--render-only" ]; then
    python3.15 "$here/retest_cex.py"
fi
python3.15 "$here/render_cex_reports.py" "$here/results/cex_latest_1b6d3a5"
