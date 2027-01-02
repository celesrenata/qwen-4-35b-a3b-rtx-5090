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
echo 'All offline checks passed'
for tree in original candidate62; do
 PYTHONPATH="$PWD/$tree:$PYTHONPATH" "$py" -B test_pause.py "$tree"
done
diff -u ../FOXFIRE-63/guard.py guard.py > guard.diff || test $? = 1
grep -q 'hot>90 and now>=until:return now+300' guard.py
grep -q 'vals\[4\]<512' guard.py
grep -q 'vals\[-1\]<3072' guard.py
