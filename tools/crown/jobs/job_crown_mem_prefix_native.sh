# CROWN CR-08 Tier 0 (gpuq job on esnixi): the prefix-reuse cases c21..c25 (native), pool on; verdict from basin_matrix.py's own checks.
MODE=native POOL_MIB=16384 CASES=c21_respell_long,c22_fork_cow,c23_incompatible_key,c24_cancel_during_share,c25_parked_reuse_pool MINCASES=5 TAG=prefix-native
. /var/lib/foxfire/crown/mem/jobs/job_crown_mem_c.sh
