#!/usr/bin/env bash
# Runs the matrix on old and new and ASSERTS the new behaviour. Exit 0 = all good.
cd "$(dirname "$0")"; export S=${S:-/tmp/3c3g-test}; rm -rf $S
C=switch:swnet01-critl1; CFG=lab_configs/critl/switch_running_config/swnet01-critl1.cfg; fail=0
chk(){ [ "$2" = "$3" ] && echo "  PASS $1" || { echo "  FAIL $1 (got '$2', want '$3')"; fail=1; }; }
for v in old new; do echo "## $v"
 ./run_scn.sh $v A_unchanged '{}'
 ./run_scn.sh $v B_real_change "{\"$C\":\"change\"}"
 ./run_scn.sh $v C_unreachable "{\"$C\":\"fail\"}"
 ./run_scn.sh $v D_unreachable_file_missing "{\"$C\":\"fail_and_rm\"}"
 ./run_scn.sh $v E_reachable_empty "{\"$C\":\"empty\"}"
 ./run_scn.sh $v F_stray_delete '{}' $CFG
 ./run_scn.sh $v G_failed_plus_real '{"switch:swnet01-critl1":"fail","switch:swnet01-scitl2":"change"}'
 ./run_scn.sh $v H_netplan '{"host:sim-scitl1":"empty","host:sim-itl1":"fail_and_rm"}'
done
echo "## assertions on NEW"
ns(){ git -C $S/wt-new-$1 diff-tree --no-commit-id --name-status -r HEAD 2>/dev/null; }
did(){ [ "$(git -C $S/wt-new-$1 rev-parse HEAD)" != "$(git -C $S/wt-base rev-parse HEAD)" ] && echo yes || echo no; }
for n in A_unchanged C_unreachable D_unreachable_file_missing E_reachable_empty F_stray_delete H_netplan; do
  chk "$n: nothing committed" "$(did $n)" no
  chk "$n: worktree identical to HEAD" "$(git -C $S/wt-new-$n status --porcelain | wc -l)" 0
done
chk "B: real change committed as M only" "$(ns B_real_change)" "M	$CFG"
chk "G: only the real change committed (no D, failed switch untouched)" "$(ns G_failed_plus_real)" "M	lab_configs/scitl2/switch_running_config/swnet01-scitl2.cfg"
echo "## sensitivity (OLD must show the bugs the fix targets)"
chk "old D committed a deletion" "$(git -C $S/wt-old-D_unreachable_file_missing diff-tree --no-commit-id --name-status -r HEAD | cut -c1)" D
chk "old E committed an emptied file" "$(git -C $S/wt-old-E_reachable_empty diff-tree --no-commit-id --name-status -r HEAD | cut -c1)" M
chk "old F committed a deletion" "$(git -C $S/wt-old-F_stray_delete diff-tree --no-commit-id --name-status -r HEAD | cut -c1)" D
[ $fail = 0 ] && echo "ALL OK" || echo "SOME FAILED"; exit $fail
