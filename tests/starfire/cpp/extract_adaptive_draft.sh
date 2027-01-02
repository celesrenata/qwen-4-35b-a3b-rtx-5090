#!/usr/bin/env bash
# tests/starfire/cpp/extract_adaptive_draft.sh - deterministic one-time extraction of the STARFIRE adaptive
# drafting controller header from the AD1 patch, for the S0.7 AD1 audit (no engine tree is present here:
# the patch's own base a8c99e0 and the nested work/starfire/basalt tree are both absent from this worktree).
#
# What it does:
#   1. reads ONLY the patch's new-file hunk for include/basalt/core/adaptive_draft.hpp
#      (patch 0001-*.patch, the hunk "@@ -0,0 +1,247 @@" - 247 lines, every one a "+" line);
#   2. strips exactly one leading "+" from each of those lines;
#   3. writes the result verbatim to <dir>/adaptive_draft.hpp (byte-faithful: the patch records the
#      original file as having no trailing newline, and the extraction preserves that);
#   4. fails loudly (exit 2) on a wrong hunk header, a wrong line count, or any line not starting
#      with "+" inside the hunk - so a corrupted or edited patch can never be extracted silently.
#
# Usage:
#   tests/starfire/cpp/extract_adaptive_draft.sh [--check] [--dir DIR] [--patch FILE]
#     (no args)          extract to tests/starfire/cpp/extracted/adaptive_draft.hpp
#     --check            do not write; exit 0 if the file at --dir would be byte-identical to the
#                        extraction, 1 if it differs or is missing (drift guard for the receipt)
#     --dir DIR          target directory (default: tests/starfire/cpp/extracted)
#     --patch FILE       the patch to read (default: the repo's patches/starfire/adaptive-drafting/0001-*.patch)
#
# Determinism: no timestamps, no randomness, no locale sensitivity; the output is a pure function of
# the patch bytes. The caller can verify it with sha256sum (recorded in the audit receipt).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

CHECK_ONLY=0
OUT_DIR="${SCRIPT_DIR}/extracted"
PATCH_FILE="${ROOT_DIR}/patches/starfire/adaptive-drafting/0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch"

while [ "$#" -gt 0 ]; do
    case "$1" in
        --check) CHECK_ONLY=1; shift ;;
        --dir) OUT_DIR="$2"; shift 2 ;;
        --patch) PATCH_FILE="$2"; shift 2 ;;
        *) echo "extract_adaptive_draft.sh: unknown argument: $1" >&2; exit 2 ;;
    esac
done

if [ ! -f "${PATCH_FILE}" ]; then
    echo "extract_adaptive_draft.sh: patch not found: ${PATCH_FILE}" >&2
    exit 2
fi

# The hunk header and its declared line count are parsed FROM THE PATCH (never hardcoded), and the
# state machine below is strict about what may sit between the file's +++ line and its hunk header:
#   - the count comes from the hunk header that FOLLOWS "+++ b/include/basalt/core/adaptive_draft.hpp"
#     (a patch whose header declares a different count, or whose hunk header is missing, is rejected);
#   - only "new file mode" / "index" lines may precede the hunk header; a "diff --git" before it means
#     the hunk header is gone and the scan must not slide into the NEXT file's hunk;
#   - inside the hunk every line must start with "+", except the trailing "\ No newline at end of
#     file" marker, which the patch records for this file's last line;
#   - after the declared count is reached, only that marker may follow.
extract() {
    # POSIX awk (mawk) has no `continue` outside a loop; the state machine is written with
    # conditionals only.  States: 0 = before the +++ line, 1 = between +++ and the hunk header,
    # 2 = inside the hunk, 3 = hunk complete (only the no-newline marker may follow).
    awk '
        BEGIN { state = 0; n = 0; want_n = -1 }
        {
            line = $0
            if (state == 0) {
                if (index(line, "+++ b/include/basalt/core/adaptive_draft.hpp") == 1) state = 1
            } else if (state == 1) {
                if (line ~ /^@@ /) {
                    if (line !~ /^@@ -0,0 \+1,[0-9]+ @@/) {
                        print "extract_adaptive_draft.sh: hunk header after +++ is not a new-file hunk: " line > "/dev/stderr"
                        exit 2
                    }
                    # "@@ -0,0 +1,247 @@": take the digits after the last comma of the header
                    # (no apostrophes inside this single-quoted awk program)
                    if (match(line, /,[0-9]+ @@/) == 0) {
                        print "extract_adaptive_draft.sh: cannot parse the line count of the hunk header: " line > "/dev/stderr"
                        exit 2
                    }
                    cnt_str = substr(line, RSTART + 1, RLENGTH - 4)
                    want_n = cnt_str + 0
                    if (want_n <= 0) {
                        print "extract_adaptive_draft.sh: hunk header declares a non-positive line count: " line > "/dev/stderr"
                        exit 2
                    }
                    state = 2
                } else if (line ~ /^diff --git /) {
                    print "extract_adaptive_draft.sh: no hunk header between +++ and the next diff --git; the hunk header is missing" > "/dev/stderr"
                    exit 2
                }
                # anything else ("new file mode", "index") is skipped
            } else if (state == 2) {
                if (line ~ /^@@ /) {
                    print "extract_adaptive_draft.sh: unexpected second hunk header inside the extraction" > "/dev/stderr"
                    exit 2
                }
                if (substr(line, 1, 1) != "+") {
                    print "extract_adaptive_draft.sh: hunk line does not start with +: " line > "/dev/stderr"
                    exit 2
                }
                n += 1
                print substr(line, 2)
                if (n == want_n) state = 3
            } else if (state == 3) {
                # after the declared count: only the no-newline-at-end-of-file marker for the last
                # line of this file may follow, then the next diff --git begins.  Anything else
                # (a stray + line, a second hunk) is a corrupted patch and is rejected.
                # (no apostrophes anywhere inside this single-quoted awk program)
                if (line ~ /^\\ No newline at end of file/) {
                    state = 4
                } else if (line ~ /^diff --git /) {
                    state = 4
                } else {
                    print "extract_adaptive_draft.sh: content after the declared " want_n " lines: " line > "/dev/stderr"
                    exit 2
                }
            }
        }
        END {
            # state 3 = hunk complete; state 4 = the no-newline marker (or the next file) was seen
            if (state != 3 && state != 4) {
                print "extract_adaptive_draft.sh: did not extract exactly " want_n " lines (state=" state ", n=" n ")" > "/dev/stderr"
                exit 2
            }
            if (n != want_n) {
                print "extract_adaptive_draft.sh: extracted " n " lines, hunk declares " want_n > "/dev/stderr"
                exit 2
            }
        }
    ' "${PATCH_FILE}"
}

tmp_out="$(mktemp)"
trap 'rm -f "${tmp_out}"' EXIT
extract > "${tmp_out}"

# the extraction is byte-faithful: the patch records the header as having no trailing newline
# ("\ No newline at end of file").  awk's print of the final line adds a newline the original file
# does not have, so strip exactly that one trailing newline (mawk has no `head -c -1`; use truncate).
# The strip happens BEFORE any comparison or write so --check and the write path see one byte stream.
last_byte="$(tail -c 1 "${tmp_out}" | od -An -c | tr -d ' \n')"
if [ "${last_byte}" = '\n' ]; then
    size=$(wc -c < "${tmp_out}")
    truncate -s "$((size - 1))" "${tmp_out}"
fi

target="${OUT_DIR}/adaptive_draft.hpp"
if [ "${CHECK_ONLY}" -eq 1 ]; then
    if [ ! -f "${target}" ]; then
        echo "extract_adaptive_draft.sh --check: ${target} does not exist" >&2
        exit 1
    fi
    if cmp -s "${tmp_out}" "${target}"; then
        echo "extract_adaptive_draft.sh --check: ${target} is byte-identical to the extraction"
        exit 0
    fi
    echo "extract_adaptive_draft.sh --check: ${target} DIFFERS from the extraction (patch edited? extraction stale?)" >&2
    exit 1
fi

mkdir -p "${OUT_DIR}"
cp "${tmp_out}" "${target}"
echo "extract_adaptive_draft.sh: extracted ${target} ($(wc -c < "${target}") bytes, $(grep -c '' "${target}") newline-terminated lines, no trailing newline, sha256 $(sha256sum "${target}" | cut -d' ' -f1))"
