#!/usr/bin/env bash
# usage: run_scn.sh <old|new> <name> '<scenario json>' [path-to-rm-after-driver]
# new = the LIVE ~/lab-team/config-snapshot-pull.{sh,py}; old = the pre-fix .bak-3c3g backups.
# Network is faked by harness_driver.py; everything else (the real .sh + real driver) runs for real
# against a scratch CLONE of the snapshot repo. Never touches the live worktree or pushes.
set -u
S=${S:-/tmp/3c3g-test}; L=$HOME/lab-team; V=$1; N=$2; export H_SCENARIO="${3:-{\}}"; export H_POSTRUN_RM="${4:-}"
if [ "$V" = new ]; then SH=$L/config-snapshot-pull.sh; PY=$L/config-snapshot-pull.py
else SH=$(ls $L/config-snapshot-pull.sh.bak-3c3g-* | head -1); PY=$(ls $L/config-snapshot-pull.py.bak-3c3g-* | head -1); fi
[ -d $S/wt-base ] || { mkdir -p $S && git clone -q $L/config-snapshots-wt $S/wt-base; }
rm -rf $S/wt-$V-$N; cp -a $S/wt-base $S/wt-$V-$N
sed -e "s#^WT=.*#WT=$S/wt-$V-$N#" -e "s#^DRIVER=.*#DRIVER=$HOME/lab-team/state/3c3g-tests/harness_driver.py#" $SH > $S/sh-$V-$N.sh
export DRIVER_UNDER_TEST=$PY CONFIG_SNAPSHOT_SKIP_PUSH=1
b=$(git -C $S/wt-$V-$N rev-parse HEAD); bash $S/sh-$V-$N.sh > $S/out-$V-$N.log 2>&1; rc=$?
a=$(git -C $S/wt-$V-$N rev-parse HEAD)
echo "[$V/$N] exit=$rc committed=$([ $b != $a ] && echo yes || echo no)"
[ $b != $a ] && git -C $S/wt-$V-$N diff-tree --no-commit-id --name-status -r HEAD | sed 's/^/    /'
exit 0
