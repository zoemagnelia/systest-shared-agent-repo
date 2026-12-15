#!/usr/bin/env python3
"""
Send an ARP packet storm to a set of target IPs (robustness test for the
FCC network-stack non-IPv4 handling fix, git.na.joby.aero Joby/Joby PR 66558).

Sibling to network_hackery/udp_probe/send_fc_udp_probe.py, but that tool only
emits IPv4/UDP. The bug this exercises is corruption when a *non-IPv4* packet
(ARP / broadcast) arrives in the stream, so this hand-builds ARP frames at
Layer 2 and blasts them through a raw AF_PACKET socket -- the "different
injection" a plain UDP socket cannot produce.

Pure Python standard library -- no third-party packages. Interface, source IP,
and the target's MAC are AUTO-DETECTED from each target IP via `ip route get` /
`ip neigh`, so none of them need to be flags. Observed on scitl2: FCCs live at
192.168.144.1-6, reached via `netA-air` on the sim PC and `netA-air-jail` on the
maint PC -- which is why the iface is discovered per-run instead of hard-coded.

READ BEFORE RUNNING -- two hard constraints from the lab (Slack, Sean Harre):
  1. BROADCAST ONLY PROPAGATES ON v3. Broadcast routes in the ESC switch were
     removed in S4TC-75865, so on v4+ a broadcast/ARP storm never reaches the
     FCC. Run broadcast mode on v3 software.
  2. The FlightTest Network Description (ND) only forwards frames addressed to a
     MAC it defines (a real LRU). Broadcast (dest MAC ff:ff:ff:ff:ff:ff) is not
     an LRU MAC, so under the ND it is dropped before the FCC. Default mode here
     targets the FCC's real MAC so frames survive the ND; use --broadcast only
     for the v3 everyone-on-the-wire variant.

--rate is PER TARGET. --ips is required, and targets must be inside the lab
subnet(s) unless --allow-any-target is given. Requires root (raw L2 send).
Transmits nothing without an explicit confirmation (press ENTER at the prompt;
ESC or Ctrl-C aborts); --dry-run shows the resolved plan and sends nothing at all.

Examples
--------
  # preview only, fully auto-detected, no packets at all:
  ./send_fc_arp_storm.py --ips 192.168.144.1 --dry-run

  # ~max ARP/s at the FCC's real MAC for 3s (survives the ND):
  sudo ./send_fc_arp_storm.py --ips 192.168.144.1 --rate 0 --duration 3

  # a paced rate (per target):
  sudo ./send_fc_arp_storm.py --ips 192.168.144.1 --rate 320000 --duration 3

  # v3-only broadcast variant:
  sudo ./send_fc_arp_storm.py --ips 192.168.144.1 --broadcast --rate 0 --duration 3
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import random
import re
import socket
import struct
import subprocess
import sys
import termios
import time
import tty

BROADCAST_MAC = "ff:ff:ff:ff:ff:ff"
ETH_P_ARP = 0x0806
ALLOWED_TARGET_NETS = ["192.168.144.0/24"]   # lab FCC subnet; override with --allow-any-target

_IP_LAST_OCTET_RANGE_RE = re.compile(r"^(\d{1,3}\.\d{1,3}\.\d{1,3}\.)(\d+)-(\d+)$")


def expand_ip_specs(specs):
    """Expand last-octet ranges like 192.168.144.4-6 into individual IPs, validated."""
    ips = []
    for spec in specs:
        m = _IP_LAST_OCTET_RANGE_RE.match(spec)
        if m:
            prefix, a, b = m.group(1), int(m.group(2)), int(m.group(3))
            if not (0 <= a <= b <= 255):
                print("Invalid IP range (need 0 <= start <= end <= 255): %s" % spec, file=sys.stderr)
                sys.exit(1)
            ips.extend("%s%d" % (prefix, o) for o in range(a, b + 1))
        else:
            ips.append(spec)
    for ip in ips:
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            print("Not a valid IPv4 address: %s" % ip, file=sys.stderr)
            sys.exit(1)
    return ips


# --- frame building (stdlib struct; no third-party deps) -----------------------

def _mac_bytes(mac):
    return bytes.fromhex(mac.replace(":", "").replace("-", ""))


def build_frame(target_ip, dst_mac, src_mac, src_ip, op):
    """A complete ARP-over-Ethernet frame as raw bytes. op=1 who-has, op=2 is-at."""
    sha = _mac_bytes(src_mac)
    tha = b"\x00\x00\x00\x00\x00\x00" if op == 1 else _mac_bytes(dst_mac)
    eth = struct.pack("!6s6sH", _mac_bytes(dst_mac), sha, ETH_P_ARP)
    arp = struct.pack("!HHBBH6s4s6s4s",
                      1, 0x0800, 6, 4, op,          # htype=Ethernet, ptype=IPv4, hlen, plen, oper
                      sha, socket.inet_aton(src_ip), tha, socket.inet_aton(target_ip))
    frame = eth + arp
    if len(frame) < 60:            # pad to the 60-byte minimum Ethernet frame
        frame += b"\x00" * (60 - len(frame))
    return frame


def iface_mac(iface):
    """The interface's own MAC, read from sysfs."""
    try:
        with open("/sys/class/net/%s/address" % iface) as f:
            return f.read().strip()
    except OSError:
        return "02:00:00:00:00:01"   # locally-administered fallback


def random_mac():
    b = [random.randint(0, 255) for _ in range(6)]
    b[0] = (b[0] | 0x02) & 0xFE       # locally administered, unicast
    return ":".join("%02x" % x for x in b)


def random_ip():
    """A random ordinary-unicast IPv4 (skips 0/127/multicast/reserved first octets)."""
    a = random.randint(1, 223)
    while a == 127:
        a = random.randint(1, 223)
    return "%d.%d.%d.%d" % (a, random.randint(0, 255), random.randint(0, 255), random.randint(1, 254))


# --- auto-detection (Linux `ip`; all read-only) --------------------------------

def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def route_to(ip):
    """(egress iface, source IP) for `ip`, from `ip route get`; (None, None) on failure.
    This is a local routing-table lookup -- it sends no packets."""
    res = _run(["ip", "route", "get", ip])
    dev = src = None
    if res.returncode == 0:
        t = res.stdout.split()
        if "dev" in t:
            dev = t[t.index("dev") + 1]
        if "src" in t:
            src = t[t.index("src") + 1]
    return dev, src


def mac_of(ip, probe=True):
    """Resolve `ip`'s MAC from the neighbor table. With probe=True, poke it once
    (one ARP/ping) to populate the cache first; probe=False reads the cache only
    (used by --dry-run so it transmits nothing)."""
    if probe:
        _run(["ping", "-c1", "-W1", ip])
    res = _run(["ip", "neigh", "show", ip])
    if res.returncode == 0 and res.stdout:
        t = res.stdout.split()
        if "lladdr" in t:
            return t[t.index("lladdr") + 1]
    return None


# --- confirm + main ------------------------------------------------------------

def confirm(jobs, rate, duration, broadcast):
    print("")
    print("  !!  LIVE ARP STORM at flight hardware  !!")
    for ip, iface, src_ip, src_mac, dst_mac in jobs:
        print("      %s  iface=%s  src_ip=%s  src_mac=%s  dst_mac=%s%s"
              % (ip, iface, src_ip, "random" if src_mac is None else src_mac,
                 dst_mac, "  (BROADCAST)" if dst_mac.lower() == BROADCAST_MAC else ""))
    print("      rate=%s pkt/s/target  duration=%.0fs" % ("max" if rate <= 0 else rate, duration))
    if broadcast:
        print("      NOTE: broadcast reaches the FCC on v3 ONLY (ESC routes removed in"
              " S4TC-75865); under the FlightTest Network Description it is dropped.")
    return _confirm_keypress()


def _confirm_keypress():
    """ENTER fires; ESC or Ctrl-C aborts; any other key is ignored. Falls back to a
    line prompt when stdin is not a TTY (piped input): a bare ENTER fires, EOF aborts."""
    prompt = "  ENTER to STORM, ESC to abort: "
    if not sys.stdin.isatty():
        try:
            input(prompt)
            return True
        except (EOFError, KeyboardInterrupt):
            return False
    print(prompt, end="", flush=True)
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            ch = sys.stdin.read(1)
            if ch in ("\r", "\n"):
                print("GO")
                return True
            if ch in ("\x1b", "\x03"):   # ESC, Ctrl-C
                print("aborted")
                return False
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def main():
    ap = argparse.ArgumentParser(
        description="Send an ARP/broadcast packet storm to device IPs (FCC robustness test).",
        epilog="typical run:  sudo %(prog)s --ips 192.168.144.1 --rate 0 --duration 3",
    )

    common = ap.add_argument_group("common", "what you normally set")
    common.add_argument("--ips", nargs="+", required=True,
                        help="target IP(s) (REQUIRED); last-octet ranges ok (e.g. 192.168.144.1 or .1-3)")
    common.add_argument("--rate", type=float, default=100.0, metavar="PPS",
                        help="packets per second PER TARGET (default 100; 0 = as fast as possible)")
    common.add_argument("--duration", type=float, default=10.0, metavar="SECONDS",
                        help="storm duration in seconds (default 10)")
    common.add_argument("--dry-run", action="store_true",
                        help="print the resolved plan and send nothing at all")

    variants = ap.add_argument_group("test variants", "special-case storm shapes")
    variants.add_argument("--broadcast", action="store_true",
                          help="send to broadcast MAC instead of the LRU MAC (v3-only; dropped under the ND)")
    variants.add_argument("--randomize-src", action="store_true",
                          help="randomize source MAC + IP each packet (simulate many hosts)")
    variants.add_argument("--op", choices=["who-has", "is-at"], default="who-has",
                          help="ARP op: who-has (request, default) or is-at (reply/gratuitous)")

    overrides = ap.add_argument_group(
        "advanced overrides",
        "all auto-detected from the target IP -- set only if auto-detect can't resolve")
    overrides.add_argument("--iface", default=None,
                           help="egress interface (default: auto via `ip route get`)")
    overrides.add_argument("--dst-mac", default=None,
                           help="destination MAC (default: auto-resolve the target's LRU MAC)")
    overrides.add_argument("--src-mac", default=None,
                           help="source MAC (default: the egress iface MAC; ignored if --randomize-src)")
    overrides.add_argument("--src-ip", default=None,
                           help="ARP sender IP (default: auto, the route source; ignored if --randomize-src)")
    overrides.add_argument("--allow-any-target", action="store_true",
                           help="allow targets outside the lab subnet(s) %s (default: refuse)"
                                % ALLOWED_TARGET_NETS)
    args = ap.parse_args()

    ips = expand_ip_specs(args.ips)
    op = 1 if args.op == "who-has" else 2

    # safety: keep targets inside the lab subnet unless explicitly overridden
    if not args.allow_any_target:
        nets = [ipaddress.ip_network(n) for n in ALLOWED_TARGET_NETS]
        for ip in ips:
            if not any(ipaddress.ip_address(ip) in n for n in nets):
                print("Target %s is outside the allowed lab subnet(s) %s. "
                      "Pass --allow-any-target to override." % (ip, ALLOWED_TARGET_NETS),
                      file=sys.stderr)
                return 1

    if not args.dry_run and hasattr(os, "geteuid") and os.geteuid() != 0:
        print("Raw L2 send needs root -- re-run with sudo (or use --dry-run).", file=sys.stderr)
        return 1

    # resolve per target: iface, src ip, src mac, dst mac (overrides win) --------
    jobs = []  # (ip, iface, src_ip, src_mac_or_None, dst_mac)
    for ip in ips:
        dev, src = route_to(ip)
        iface = args.iface or dev
        if not iface:
            print("Could not determine interface for %s -- pass --iface." % ip, file=sys.stderr)
            return 1
        src_ip = args.src_ip or src or "0.0.0.0"

        if args.broadcast:
            dst_mac = BROADCAST_MAC
        elif args.dst_mac:
            dst_mac = args.dst_mac
        else:
            dst_mac = mac_of(ip, probe=not args.dry_run)
            if not dst_mac:
                if args.dry_run:
                    dst_mac = "(auto at run time)"
                else:
                    print("Could not resolve MAC for %s -- pass --dst-mac or --broadcast."
                          % ip, file=sys.stderr)
                    return 1

        src_mac = None if args.randomize_src else (args.src_mac or iface_mac(iface))
        jobs.append((ip, iface, src_ip, src_mac, dst_mac))

    approx = "max" if args.rate <= 0 else int(args.rate * args.duration * len(jobs))
    print("ARP storm plan: op=%s rate=%s/s/target duration=%.0fs targets=%d (~%s pkts total)"
          % (args.op, "max" if args.rate <= 0 else args.rate, args.duration, len(jobs), approx))
    for ip, iface, src_ip, src_mac, dst_mac in jobs:
        print("  -> %-15s iface=%s src_ip=%s src_mac=%s dst_mac=%s%s"
              % (ip, iface, src_ip, "random" if src_mac is None else src_mac,
                 dst_mac, "  (BROADCAST)" if dst_mac.lower() == BROADCAST_MAC else ""))

    if args.dry_run:
        print("dry-run: no packets sent.")
        return 0

    if not confirm(jobs, args.rate, args.duration, args.broadcast):
        print("aborted.")
        return 1

    # one raw AF_PACKET socket per interface
    socks = {}
    for ip, iface, src_ip, src_mac, dst_mac in jobs:
        if iface not in socks:
            so = socket.socket(socket.AF_PACKET, socket.SOCK_RAW)
            so.bind((iface, 0))
            socks[iface] = so

    prebuilt = None
    if not args.randomize_src:
        prebuilt = [(socks[iface], build_frame(ip, dst_mac, src_mac, src_ip, op))
                    for (ip, iface, src_ip, src_mac, dst_mac) in jobs]

    sent = 0
    njobs = len(jobs)
    start = time.monotonic()
    end = start + args.duration
    print("storming... (Ctrl-C to stop early)")
    try:
        while True:
            now = time.monotonic()
            if now >= end:
                break
            # catch-up pacing; --rate is PER TARGET, so the aggregate cap is rate*njobs
            if args.rate > 0 and sent >= args.rate * (now - start) * njobs:
                time.sleep(0.0002)
                continue
            if args.randomize_src:
                ip, iface, src_ip, _sm, dst_mac = jobs[sent % njobs]
                socks[iface].send(build_frame(ip, dst_mac, random_mac(), random_ip(), op))
            else:
                so, frame = prebuilt[sent % njobs]
                so.send(frame)
            sent += 1
    except KeyboardInterrupt:
        print("\ninterrupted.")
    finally:
        for so in socks.values():
            so.close()

    elapsed = max(time.monotonic() - start, 1e-6)
    print("done: %d ARP frame(s) in %.1fs (~%.0f/s total, ~%.0f/s/target)."
          % (sent, elapsed, sent / elapsed, sent / elapsed / njobs))
    print("NOTE: judge pass/fail on the LRU ITSELF (console/operator). A flight LRU's"
          " ICMP responder can keep answering straight through a reset, so ping/network"
          " liveness is NOT a reliable reboot detector here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
