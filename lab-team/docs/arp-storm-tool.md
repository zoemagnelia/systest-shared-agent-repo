# send_fc_arp_storm.py — FCC ARP-storm robustness test

**Owner:** Rashad (ITL/systems-test) · **PR:** Joby/SVOps #351 (`feature/arp-storm-fcc-robustness`) · **Related fix:** Joby/Joby PR 66558
**Lives on:** maint-scitl2 `~/SVOps/network_hackery/arp_storm/` (runnable) · dev box `~/lab-team/arp_storm/` (reference copy)
**Run it from:** the **maint PC only** — see "Where to run" below.

## One line
Floods a target FCC with **ARP (non-IPv4) frames** at a chosen packet rate to exercise the
flight-computer network-stack path hardened in **PR 66558** (corruption when a non-IPv4 packet —
ARP / broadcast — arrives inside the UDP stream). A pre-fix FCC reboots + throws a data-abort
assert; a fixed FCC rides through untouched.

## Why it exists
PR 66558 fixes a crash where a malformed non-IPv4 packet corrupts a pointer/length in the FCC's
receive path. The sibling `udp_probe/` tool only emits IPv4/UDP, so it can't reproduce it — the
bug needs Layer-2 ARP injection. This tool hand-builds a 60-byte Ethernet+ARP frame with `struct`
and blasts it through a raw `AF_PACKET` socket (~800k pkt/s), giving an A/B that proves the fix.

## How it works
1. **Resolve (no flags).** `ip route get <ip>` → egress interface + source IP; ping + `ip neigh`
   → the target's MAC. Everything is derived from just the target IP.
2. **Build one ARP frame** by hand (`Ethernet(dst=FCC MAC) / ARP(who-has)`); the ARP payload is the
   non-IPv4 input under test.
3. **Blast** the pre-built bytes in a tight raw-socket loop; catch-up pacing keeps `--rate` accurate.

## Everyday use (on maint-scitl2)
```bash
cd ~/SVOps/network_hackery/arp_storm         # only on the feature branch; else use ~/send_fc_arp_storm.py
./send_fc_arp_storm.py --ips 192.168.144.1 --dry-run        # preview, sends nothing
sudo ./send_fc_arp_storm.py --ips 192.168.144.1 --rate 50000 --duration 3    # real storm
sudo ./send_fc_arp_storm.py --ips 192.168.144.1-3 --rate 50000 --duration 3  # all 3 FCCs
```
- `--rate` = packets/sec **per target** (`0` = max). `--duration` = seconds. Surface is just
  `--ips` / `--rate` / `--duration` (+ `--dry-run`); the rest is auto-detected — see `--help`.
- Each frame is 60 B, so 50k/s ≈ 24 Mbps (~2.4% of a gig link). This is a **packet-rate** stressor,
  not a bandwidth one — the FCC chokes on packet *processing*.
- Real run requires pressing **ENTER** at the prompt (**ESC** / Ctrl-C aborts).

## Where to run (important)
Run **only from the maint PC** (`itl.service@10.1.187.202`): it's the host on the FCC flight VLAN
(`netA-air-jail`, src `192.168.144.202`). The **dev box can't reach the FCC net** — the copy at
`~/lab-team/arp_storm/` is **reference-only, not runnable against hardware.** FCCs are FCC1/2/3 at
`192.168.144.1-3`.

## Reading the result (detection caveat)
`ping` and CPU are misleading — the FCC's ICMP answers *through* a reset and CPU just spikes. Judge
pass/fail from the **FCC-side assert** or the **`LruUptime`** telemetry dropping to zero, not ping:
```bash
~/svops/bin/udp_console 192.168.144.1 -n -c F -l ~/fcc1_assert.log   # dump assert → file
~/svops/bin/udp_console 192.168.144.1 -n -c E                        # clear assert (verify+retry; UDP drops)
```
`act get-error-logs` needs JFlash v2 (= `s4tc-v4`+); on v3.x read the assert with `udp_console`.

## Findings (SCITL-2, 2026-11)
Pre-fix (`s4tc-v3.13`, loaded as `s4tc-v3-b303`) vs fixed (`s4tc-v3.13-b002`, has PR 66558):

| Rate (/FCC) | fixed (b002) | pre-fix (v3.13) |
|---|---|---|
| 50k / 75k / 100k / 250k | no reboot (uptime held) | reboot + data abort |

- **The fix eliminates the reboot** — uptime runs continuously through every storm, all rates.
- **Pre-fix reboots + data-aborts down to 50k/s**, on all three FCCs (simultaneous 50k at 1+2+3
  reset all three). Assert = `Data access abort (illegal address)` in a `*SendReceiveTransport`
  task; fault PC clusters `0x00d6f05c`–`0x00d6f068`, garbage fault address each run — the corrupted
  pointer/length class PR 66558 fixes.

## Network constraints (per Sean Harre)
- **Broadcast only propagates on v3** (ESC broadcast routes removed in S4TC-75865); on v4+ use
  **unicast** (the default). The FlightTest ND forwards only to defined LRU MACs, so broadcast dies
  at the switch — unicast to the FCC's MAC survives.
- Flight segment uses **static ARP** (FCC doesn't answer dynamic ARP); the storm injects regardless,
  it doesn't rely on a reply.

## Safety
- **Reboots real hardware** on a pre-fix build — confirm the lab is free and the LRU healthy first.
- `--ips` is required (no default-target footgun); targets must be in `192.168.144.0/24` unless
  `--allow-any-target`. `--dry-run` sends nothing (reads the MAC from cache).

## Tests
`test_send_fc_arp_storm.py` covers the pure functions (frame layout, IP-spec validation, random
generators), no network/root: `python3 -m unittest test_send_fc_arp_storm`.
