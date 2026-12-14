# Move the ninja `build` statements of the listed objects to the front of build.ninja, in list order.
#   awk -v list=FILE -f ninja-front-load.awk build.ninja > build.ninja.new
# Ninja starts ready edges of equal critical-path weight in file order, so a long CUDA TU listed late starts late and sets the
# tail of the build. FILE has one pattern per line (a source path tail such as kernels/dec_moe.cu, longest-first); `#` lines
# and blanks are ignored. Nothing is edited inside a statement, only the order of statements, and `rule`/`include`/variable
# lines before the first `build` stay where they are, so every compile and link command line is unchanged.
# Order alone is not enough: ninja ranks ready edges by critical-path weight first (1 per non-phony edge down to the last consumer,
# CMake's order-only static-library chain gives platform/core/kernels weights 10 to 15) and file order only breaks ties, while the
# giant TUs sit at weight 9 and start after about 90 higher-ranked edges. With -v boost=N the first N listed objects are also made
# inputs of a chain of 20 no-op edges (`true`), which lifts their weight to 21 so they start first. The chain is a scheduling hint:
# it produces no file, is added to the default targets, and runs after the last boosted object finishes (about 20 ms).
BEGIN { while ((getline p < list) > 0) { if (p ~ /^#/ || p == "") continue; pat[++n] = p } }
function flush_block(   i, o, k, hit) {
  if (nb == 0) return
  o = blk[1]; sub(/^build /, "", o); sub(/[ :].*/, "", o); hit = 0
  for (k = 1; k <= n; k++) { s = "/" pat[k] ".o"; if (length(o) >= length(s) && substr(o, length(o) - length(s) + 1) == s) { hit = k; break } }
  txt = ""; for (i = 1; i <= nb; i++) txt = txt blk[i] "\n"
  if (hit) { front[hit] = txt; if (hit <= boost + 0) bo = bo " " o } else rest = rest txt
  nb = 0
}
{
  if ($0 ~ /^build /) { flush_block(); started = 1; blk[++nb] = $0; next }
  if (started && nb > 0 && $0 ~ /^[ \t]/) { blk[++nb] = $0; next }
  flush_block()
  if (started) rest = rest $0 "\n"; else head = head $0 "\n"
}
END {
  flush_block()
  printf "%s", head
  for (k = 1; k <= n; k++) printf "%s", front[k]
  printf "%s", rest
  if (boost + 0 > 0 && bo != "") {
    print "rule FF_SCHEDULING_HINT\n  command = true\n  description = scheduling hint (no output)"
    print "build ff_hint_0: FF_SCHEDULING_HINT" bo
    for (i = 1; i < 20; i++) print "build ff_hint_" i ": FF_SCHEDULING_HINT ff_hint_" (i - 1)
    print "default ff_hint_19"
  }
}
