# ITL Flight Events — full investigation write-up

**Author:** Rashad Ajward · **Date:** 2026-09-15
**Subject:** VFT "Flight Events" not recording at the ITL (worked at SCITL2/SCITL1)
**Status:** SOLVED — fixed and verified end-to-end (pcap on the box + Grafana)

---

## 1. The symptom

VFT Flight Events (the flag/note button an operator presses — "Test 1", takeoff markers, etc.) recorded correctly at SCITL2 and SCITL1, but at the ITL nothing showed up on the recorder's flight-event panel in Grafana. Everything *else* recorded fine (aircraft mode, telemetry), so the recorder itself was clearly alive.

Cindy's original hunch framed the whole hunt and turned out to be exactly right:

> "The event packets need to get sent by the ground HRR, over the flight network to the ESCs and then get mirrored. But when I send a packet from the ground to the air HRR, I see it on the **utility port, but not on the mirror ports** — so I'm guessing there's an alternate path."

Hold onto "utility port yes, mirror port no." That is literally the answer.

---

## 2. How we approached it — follow one flag, hop by hop

Rather than theorize, we tracked a single flag with a unique note (ZEBRA9, then others) from the button press all the way to disk, proving or disproving each hop with live evidence.

![The flight-event path](itl-fe-01-datapath.svg)

**What we confirmed, in order:**

1. **Operator → server → Kafka ✓.** We consumed the bridge's Kafka topic (`…VehicleCommands`) live while clicking, using a throwaway `kcat` pod. Every flag (Test 1–8) landed as a readable command, each addressed to **both** FSDRs (`.144.226` and `.144.227`). No drops.
2. **Kafka → bridge ✓.** The ITL bridge (`vft-bridge-0`, v6.10.3.1) was healthy and consuming.
3. **Bridge → FSDR ✓.** We captured on the wire at the FSDRs and saw the flag's note text arrive physically. It reaches the recorder hosts.
4. **FSDR → recording:** here it split:
   - **Ground recorder (hrr93a, VLAN 651): ✓ records every flag** — confirmed directly in Grafana; all the events lined up with the send times.
   - **Air recorder (hrr155a): ✗ nothing** — the panel everyone watches was empty.

**This isolated the entire problem to one place:** the air recorder was not ingesting a flag that physically reached its host. It ruled out the operator, server, Kafka, the bridge, the bridge *version*, and basic delivery — all of which had been suspects at various points.

---

## 3. Understanding how the recorder actually captures

The ITL recorder runs in "mirror mode": it has no normal IP on the flight network. Instead it captures on a set of interfaces named `data1`, `data2`, `data3` (plus a quiet management interface called `utility`). The recorder's config (`unit a` = the air-blue recorder) listened only on `data1/2/3`.

We captured directly on those `data1/2/3` cards while clicking flags:
- ~30,000 packets/sec of routine telemetry flowed across them (so the cards are alive and this is why routine data records).
- **The flag itself: zero hits**, across hundreds of thousands of packets.

Meanwhile, capturing on the `utility` interface: **the flag was right there.** This is Cindy's "utility yes, mirror no," pinned to an exact interface.

> **Care with test timing:** an early version of the capture used a two-step start/stop that made it easy to click at the wrong moment and get a false zero. We re-ran it with a fixed 20-second window and `utility` as a built-in control (which showed 14 flag hits, proving the clicks registered) — the `data1/2/3` cards still showed **zero**. The gap was real, not a timing artifact.

---

## 4. The reference: why SCITL2 works

We used SCITL2 — the working lab, same recorder software — as a live control the whole way.

![Why SCITL2 works and the ITL didn't](itl-fe-03-itl-vs-scitl2.svg)

- **SCITL2 has a real mirror (SPAN):** its switch is configured to copy *all* flight-net traffic to the recorder's capture port. Because it copies everything, it also copies the flag (which is a *unicast* packet to the FSDR). We proved this by capturing on SCITL2's own recorder cards and clicking a flag — it appeared (10 hits) and showed in Grafana.
- **That capture also gave us the flag's exact fingerprint:** the note isn't a special packet — it **piggybacks the normal HRR→FSDR telemetry stream**, as a matched pair per flag:
  - `192.168.144.160:14001 → .227:14002` (air HRR → air FSDR)
  - `192.168.144.162:14001 → .226:14002` (ground HRR → ground FSDR)

- **The ITL has no such mirror.** Instead, the recorder "claims" a specific list of ~43 flight-net addresses (via a proxy/ARP mechanism), and only traffic to *those* addresses reaches its capture cards. When we listed what was actually on the recorder's switch port, all 43 entries were the recorder's own claimed addresses — and crucially, **`.226` and `.227` (the flag's destinations) were not among them.** So the flag was never delivered to the capture cards. It lands on `utility` because `.226` is literally the address of hrr155's own `utility` interface.

---

## 5. Root cause

![The root cause and the fix](itl-fe-02-rootcause-fix.svg)

**The flag was always arriving at the air recorder host — on the `utility` network card — but the recorder was only listening on `data1/2/3`.** So it sat there unread. Routine telemetry (which floods to the capture cards) recorded fine; the flag (a unicast to `.226`, which lands on `utility`) did not.

Not the operator, server, Kafka, the bridge, the bridge version, the FSDR, the earlier "native-VLAN leak" theory, the ground-HRR isolation, or a general mirror gap. It was: **the recorder listening on the wrong interface for where the flag is addressed.**

---

## 6. Why we did *not* fix it at the switch

The tempting "matching" fix was to build the SPAN the ITL lacks. We traced the recorder's switch port to decide, and rejected it:
- The port the recorder uses (swnet12 `2/27`) is a **dedicated "claim" link** — all 43 MACs on it are the recorder's own proxied addresses, not independent devices.
- Converting that port into a mirror destination would **break the 43 addresses it currently records** (it could no longer transmit its address claims).
- A *proper* SPAN would need a **spare switch port plus physically re-cabling** a recorder card — a much bigger, shared-fabric change.

So a real switch fix would be both riskier and more invasive than a one-line recorder change, for no functional gain over listening on the interface the flag already arrives on.

---

## 7. The fix

Add `utility` to the air-blue recorder's (`unit a`) `listen_interfaces` — one line:

```yaml
# recorder-config ConfigMap, namespace joby-recorder, key 10-platform.yaml
units:
  a:
    listen_interfaces:
      - data1
      - data2
      - data3
      - utility        # <-- added
    tags:
      telemetry.network: blue
```

`utility` is a quiet interface (~220 pps), so the extra load is negligible, and the flag — addressed to this very host — gets written under the air-blue recorder, which is exactly the recorder the Grafana panel queries.

**Verified two ways:**
1. **On the box:** after adding the line and restarting the recorder pods, a **new capture stream appeared** (the recorder writes one pcap per interface; the 4th `…_d_…pcap` = `utility`), and grepping it found the flag note **VICTORY1** written to disk within seconds.
2. **In Grafana:** the **VICTORY1 / eTakeOff** event now shows on the **hrr155a (air blue net)** flight-event panel — the panel that was empty the entire investigation.

Full chain now closed: **operator → server → Kafka → bridge → FSDR → recorded.**

---

## 8. Theories raised and ruled out (so they don't get re-litigated)

- **Air-HRR air-mode reachability** — a real, separate bug (maint PC couldn't reach the air HRR in air mode); found and fixed independently. Not the flight-event cause.
- **Ground-HRR isolation / native-VLAN leak (651↔661)** — a real fabric oddity, but not what stopped flight events recording.
- **Bridge version (old v6.10.3.1 Kafka bridge)** — bridge consumes and delivers fine; verified on the wire.
- **A missing switch mirror / mirror-destination port** — the recorder isn't fed by a SPAN at all on the ITL; it's the claim/proxy scheme, and the fix is on the recorder, not the switch.

---

## 9. Loose end — make the fix durable

The change was applied as a live edit to the running ConfigMap. That ConfigMap is rendered from a **source manifest in the repo** (confirmed by its `last-applied-configuration` annotation), so **the live edit will be reverted on the next deploy/GitOps sync.** To make it permanent, the same one line must be added to that source manifest and merged. (Tracking this as the follow-up.)

---

## 10. Rollback

The live edit is fully reversible. To revert:

```bash
# restore the pre-change ConfigMap that was backed up before editing
kubectl -n joby-recorder apply -f /tmp/recorder-config.bak.<timestamp>.yaml
# restart the recorder so it re-reads the reverted config
kubectl -n joby-recorder delete pod hrr-record-0 hrr-record-1
```

Or simply remove the `- utility` line from `unit a` in the ConfigMap and restart the same pods. No switch or hardware changes were made, so there is nothing else to undo.
