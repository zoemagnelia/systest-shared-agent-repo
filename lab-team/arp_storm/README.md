# ARP storm — FCC non-IPv4 robustness test

`send_fc_arp_storm.py` floods a target LRU with **ARP (non-IPv4) frames** to exercise
the flight-computer network-stack path hardened in **Joby/Joby PR 66558** (corruption
when a non-IPv4 packet — ARP / broadcast — arrives inside the UDP stream).

Sibling to [`../udp_probe/`](../udp_probe/): that tool only emits IPv4/UDP, so it can't
reproduce this — the non-IPv4 case needs Layer-2 ARP injection, which this does by
hand-building the frame and sending it through a raw socket.

## Requirements

- **Python 3 standard library only — no third-party packages.**
- **root** (raw L2 socket) — run with `sudo`.

## Quick start

```bash
# preview only — resolves iface/MAC, sends nothing:
./send_fc_arp_storm.py --ips 192.168.144.1 --dry-run

# real storm (REBOOTS a pre-fix FCC) — press ENTER at the prompt (ESC aborts):
sudo ./send_fc_arp_storm.py --ips 192.168.144.1 --rate 50000 --duration 3
```

Everyday surface is just `--ips`, `--rate`, `--duration` (+ `--dry-run`); everything else is
auto-detected or a niche variant — see `--help`.

## How it works

1. **Resolve (no flags).** `ip route get <ip>` -> egress interface + source IP; ping + `ip neigh`
   -> the target's MAC. So interface/MACs/IP are derived from just the target IP.
2. **Build one ARP frame.** The 60-byte Ethernet+ARP frame is assembled by hand with `struct`
   (`Ethernet(dst=LRU MAC) / ARP(who-has)`). The ARP payload is the non-IPv4 input under test.
3. **Blast.** A raw `AF_PACKET` socket sends the pre-built frame bytes in a tight loop (catch-up
   pacing makes `--rate` accurate). This reaches ~800k pkt/s because there is no per-packet
   stack work — the same bytes are shoved out repeatedly.

## Storm size & how to control it

- **Size = rate x duration.** `--rate` is packets/sec **per target** (`0` = max, ~800k/s on the
  maint PC); `--duration` is seconds. With several targets (a range) the aggregate on the wire is
  `rate x targets` (round-robin).
- Each frame is 60 bytes, so e.g. 50k/s is only ~24 Mbps (~2.4% of a gig link) — this is a
  **packet-rate** stressor, **not** a bandwidth one. The FCC chokes on packet *processing*.
- `--randomize-src` fakes a new source MAC+IP per packet. `--broadcast` sends to the broadcast
  MAC (v3-only, see below). `--op` picks who-has / is-at.

## Data pathway

```
script -> netA-air-jail (maint NIC) -> switch / ESC -> FCC NIC -> FCC stack -> ARP handler
                                                                     '-- PR 66558's path
```

## Network constraints (per Sean Harre)

- **Broadcast only propagates on v3.** ESC broadcast routes were removed in **S4TC-75865**, so on
  v4+ a broadcast storm dies at the switch. Use **unicast** (the default).
- **FlightTest Network Description (ND)** forwards only to defined LRU MACs, so a broadcast frame
  is dropped before the FCC. The default **unicast to the FCC's MAC** survives it.
- The flight segment uses **static ARP** (the FCC does not answer dynamic ARP). The storm injects
  ARP frames regardless — it does not rely on any reply.

## Findings (SCITL-2, 2026-11)

Tested **pre-fix** (`s4tc-v3.13` base, loaded as `s4tc-v3-b303`, USID `61d1c05...`) vs
**fixed** (`s4tc-v3.13-b002`, USID `be44ae...`, contains PR 66558).

| Rate (/FCC) | `s4tc-v3.13-b002` (fix) | `s4tc-v3.13` (pre-fix) |
|---|---|---|
| 50k  | no reboot | reboot + data abort |
| 75k  | no reboot | reboot + data abort |
| 100k | no reboot | reboot + data abort |
| 250k | no reboot | reboot + data abort |

- **The fix eliminates the reboot.** On the fixed build the FCC uptime (`LruUptime`) runs
  continuously through every storm — no reset at any rate tested.
- **Pre-fix reboots + data-aborts down to 50k/s**, on all three FCCs (a simultaneous 50k storm at
  FCC1+2+3 reset all three). The assert is `Data access abort (illegal address)` in a
  `*SendReceiveTransport` task; the fault PC clusters at `0x00d6f05c`-`0x00d6f068` with a
  different (garbage) fault address each run — a corrupted pointer/length from the malformed
  non-IPv4 input, i.e. the corruption class PR 66558 fixes.
- **Detection caveat:** `ping` and CPU are misleading — the FCC's ICMP answers through a reset and
  CPU just spikes. Judge pass/fail from the **FCC-side assert** (`udp_console <ip> -c F`) or the
  **`LruUptime`** telemetry dropping to zero, not from ping. (Error-log download via
  `act get-error-logs` needs JFlash v2 = `s4tc-v4`+; on v3.x read the assert with `udp_console`.)

## Safety

- **This reboots real hardware** on a pre-fix build. Confirm the lab is free and the LRU healthy
  before running.
- **`--ips` is required** (no default-target footgun), and targets must be inside the lab
  subnet(s) `192.168.144.0/24` unless you pass `--allow-any-target`.
- Every real run requires pressing **ENTER** at the prompt (**ESC** or Ctrl-C aborts).
  `--dry-run` previews and sends nothing at all (it reads the target MAC from cache).

## Tests

`test_send_fc_arp_storm.py` covers the pure functions (frame layout, IP-spec validation, random
generators) with no network or root: `python3 -m unittest test_send_fc_arp_storm`.
