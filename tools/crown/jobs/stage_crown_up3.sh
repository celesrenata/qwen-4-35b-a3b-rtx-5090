#!/bin/bash
# Stage the up3 job directory on esnixi (/var/lib/foxfire/crown/up3/jobs): usage stage_crown_up3.sh QDIR BASIN_MATRIX_GUARDED RC2_OUT RC2_SHA RC2_TESTS
# QDIR = main checkout (tools/crown), BASIN_MATRIX_GUARDED = tools/leviathan/basin_matrix.py of the crown-up3 tree with the identity_guard edit.
# Rewrites the crown-mem job scripts' HERE to the up3 dir (the engine comes from CROWN_ENV, the cap script is made to read it too).
set -e
Q=$1; BM=$2; ENGINE=$3; ESHA=$4; TESTS=$5
H=root@192.168.133.3; J=/var/lib/foxfire/crown/up3/jobs
CTL=/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2; CTLSHA=11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc
ssh $H "mkdir -p $J/crown $J/mem && cp -a /var/lib/foxfire/crown/rc/jobs/{crown_allowed_tools.py,lv01_smoke.py,basalt-tree} $J/ && rsync -a --exclude basalt-tree --exclude __pycache__ /var/lib/foxfire/crown/mem/jobs/ $J/mem/ && ln -sfn /var/lib/foxfire/crown/mem/jobs/basalt-tree $J/mem/basalt-tree"
rsync -a $Q/tools/crown/identity_guard.py $Q/tools/crown/spec_probe_crown.py $Q/tools/crown/cancel_probe.py $H:$J/
rsync -a $Q/tools/crown/identity_guard.py $H:$J/crown/
rsync -a $BM $H:$J/mem/basin_matrix.py
ssh $H "cd $J/mem && sed -i 's#^HERE=/var/lib/foxfire/crown/mem/jobs#HERE=$J/mem#; s#^\. \$HERE/crown\.env#. \${CROWN_ENV:-\$HERE/crown.env}#' job_crown_mem_*.sh && grep -n '^HERE=\|^\. .*env' job_crown_mem_c.sh job_crown_mem_cap.sh job_crown_mem_prefix_bench.sh"
printf 'CROWN_ENGINE=%s\nCROWN_ENGINE_SHA256=%s\nCROWN_TESTS=%s\nCROWN_CTL=%s\nCROWN_CTL_SHA256=%s\n' $ENGINE $ESHA $TESTS $CTL $CTLSHA | ssh $H "cat > $J/crown_rc2.env"
ssh $H "cat $J/crown_rc2.env; ls $J"
