set -eu
bash campaign.sh long previous 1
COMPACT=1 FAST=1 FUSE=1 bash campaign.sh long tuned 2
COMPACT=1 FAST=1 FUSE=1 bash campaign.sh safety
COMPACT=1 FAST=1 FUSE=1 bash campaign.sh short repeat 2
