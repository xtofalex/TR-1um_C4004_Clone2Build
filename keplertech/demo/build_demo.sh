#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
export PYTHONPATH="$here/tools/kepler-formal/build/src/bin:$here/tools/kepler-formal/thirdparty/naja/src/najaeda:$here/tools/naja-schematic-latest/python"
export NAJA_SCHEMATIC_RENDER="$here/tools/naja-schematic-latest/build-render/naja-schematic-render"
python3.15 "$here/demo/build_demo.py" "$@"
