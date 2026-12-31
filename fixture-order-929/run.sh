#!/bin/sh
# Use a fresh results directory for each run. Run from this directory.
set -eu
out=${1:?Usage: sh run.sh baseline|patched|workers}
case "$out" in
  baseline|patched) set -- ;;
  workers) set -- -p xdist.plugin -n 2 ;;
  *) echo "Expected baseline, patched or workers" >&2; exit 2 ;;
esac
mkdir "$out"
python -B generate.py
AUDIT="$PWD/$out/trace" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest \
    -q -p no:cacheprovider -p allure_pytest.plugin -p matrix_clock \
    --alluredir="$out/raw" "$@" ten
allure generate "$out/raw" -o "$out/report"
if [ "$out" = baseline ]; then
    python -B verify.py "$out" --baseline
else
    python -B verify.py "$out"
fi
