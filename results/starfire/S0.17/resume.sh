set -eu
test "$(readlink /proc/2779826/cwd)" = "$PWD/obj"
for pid in 2779989 2779990 2779991 2781710;do if [ "$(ps -o ppid= -p "$pid"|tr -d ' ')" = 2779826 ] && [ "$(ps -o pgid= -p "$pid"|tr -d ' ')" = "$pid" ];then kill -CONT -- "-$pid" || :;fi; done
kill -CONT 2779826
