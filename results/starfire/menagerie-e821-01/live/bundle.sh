set -eu
d=$PWD
cd ../../../../..//menagerie/src
printf 'module.exports={}' >"$d/empty.cjs"
node_modules/.bin/esbuild core/assistant-message/NativeToolCallParser.ts --bundle --platform=node --format=cjs --alias:vscode="$d/empty.cjs" --outfile="$d/native.cjs"
