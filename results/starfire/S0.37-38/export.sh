set -eu
cd traces
for n in traceA traceB;do
 "$(cat ../nsys.path)" export --type sqlite --output "$n.sqlite" "$n.nsys-rep" > "$n.export" 2>&1
done
