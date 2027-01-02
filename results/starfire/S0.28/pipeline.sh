set -eu
export COMPACT=1 FAST=1 FUSE=1
TUNE=1 bash campaign.sh profile fast
bash campaign.sh short fast
