set -eu
py=$1
run=$2
build=$3
tree=$4
writers=$5
"$py" -B prepare.py "$run" 2 3 4 5 6 7 >changes.txt
cat changes.txt
python3 -B build.py "$tree" "$build/one" "$build" "$build" "$writers" > build.log 2>&1
sha256sum "$build/../one.sh" "$build"/one/{trace.py,history,plain,refine,extended.json} "$tree/port/data/profiles/qwen4exp-40x256.prof" >one.lock
cp one.lock "$build/one/"
