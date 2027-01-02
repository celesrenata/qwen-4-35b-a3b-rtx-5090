set -euo pipefail
d=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$d/../../.." && pwd)
cd "$project/../menagerie"
tmp=$(mktemp -d)
printf '%s\n' 'module.exports = {}' > "$tmp/empty.cjs"
( cd src;node_modules/.bin/esbuild core/assistant-message/NativeToolCallParser.ts --bundle --platform=node --format=cjs --alias:vscode="$tmp/empty.cjs" --outfile="$tmp/native.cjs" )
{ node --version;git rev-parse HEAD;git -C ../OmniRoute rev-parse HEAD;sha256sum "$project/tools/starfire/menagerie_handoff_probe.mjs" src/core/task/normalizeWorkerResult.ts ../OmniRoute/open-sse/utils/toolCallArguments.ts src/core/assistant-message/NativeToolCallParser.ts; } > "$d/inputs.txt"
node --import tsx "$project/tools/starfire/menagerie_handoff_probe.mjs" "$tmp/native.cjs" |tee "$d/results.jsonl"
