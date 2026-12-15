#!/usr/bin/env bash
LABEL="${1:-snap}"
TS=$(date -u +%Y%m%dT%H%M%SZ)
OUT=~/lab-team/state/psu-diag/${TS}-${LABEL}.txt
ssh -o ConnectTimeout=12 -o BatchMode=yes joby@10.1.187.64 "bash -s" < ~/lab-team/psu-diag-jump.sh > "$OUT" 2>&1
echo "snapshot -> $OUT  [$LABEL]"
echo "===== WEBSERVICE / REACH ====="
sed -n '/### WEBSERVICE/,/### SWITCH/p' "$OUT" | grep -vE '### SWITCH'
echo "===== PER-PORT (2/10=PXI  1/5=PS1 1/6=PS2 1/7=PS3 1/8=PS4) ====="
awk '
  /Port Counters for port/{ if(p)dump(); split($0,a,"port "); p=a[2]; link=""; brx=btx=urx=utx=fcs=rxe=prx=ptx="" }
  /Link Status/{ link=$NF }
  /Bytes Rx/{ brx=$4; btx=$8 }
  /Unicast Rx *:/{ urx=$4; utx=$8 }
  /Unicast Rx \(Pkts\/sec\)/{ prx=$5; ptx=$9 }
  /FCS Rx/{ fcs=$4 }
  /Total Rx Errors/{ rxe=$5 }
  END{ if(p)dump() }
  function dump(){ printf "%-5s link=%-4s  pkts/s rx=%-6s tx=%-6s  FCS=%-4s RxErr=%-4s  Bpkts rx=%-12s tx=%-12s\n", p,link,prx,ptx,fcs,rxe,urx,utx }
' "$OUT"
