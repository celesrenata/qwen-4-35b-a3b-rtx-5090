set -eu
TRACE=1 bash campaign.sh short oldtrace
TRACE=1 COMPACT=1 FAST=1 FUSE=1 bash campaign.sh short newtrace
