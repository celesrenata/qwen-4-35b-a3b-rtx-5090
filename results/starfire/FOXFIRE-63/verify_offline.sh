set -euo pipefail
source path.sh
for f in *.sh raw/bin/basalt enhanced/bin/basalt engine-entry; do bash -n "$f"; done
./test
"$py" -B offline_test.py
"$py" -B test_controller.py
for arm in enhanced raw; do
 "$arm/bin/basalt" serve "$PWD/not-a-model" --python "$py" --help > "$arm/help.txt"
 grep -q -- '--max-running' "$arm/help.txt"
done
sha256sum -c engine.sha256
test "$(readlink -f engine)" != "$B"
cmp <(sed s/foxfire62/foxfire63/g ../FOXFIRE-62/guard.py) guard.py
echo 'All offline checks passed'
