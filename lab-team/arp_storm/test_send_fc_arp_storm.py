#!/usr/bin/env python3
"""Pure-function tests for send_fc_arp_storm (no network, no root).

Run:  python3 -m unittest test_send_fc_arp_storm
"""

import importlib.util
import ipaddress
import os
import struct
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SPEC = importlib.util.spec_from_file_location(
    "sfas", os.path.join(_HERE, "send_fc_arp_storm.py"))
sfas = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sfas)

DST = "02:42:c0:a8:90:01"
SRC = "02:42:c0:a8:90:ca"
SIP = "192.168.144.202"
TIP = "192.168.144.1"


class FrameTests(unittest.TestCase):
    def test_padded_to_60(self):
        self.assertEqual(len(sfas.build_frame(TIP, DST, SRC, SIP, 1)), 60)

    def test_ethertype_is_arp(self):
        self.assertEqual(sfas.build_frame(TIP, DST, SRC, SIP, 1)[12:14], b"\x08\x06")

    def test_arp_header_fields(self):
        f = sfas.build_frame(TIP, DST, SRC, SIP, 1)
        htype, ptype, hlen, plen, oper = struct.unpack("!HHBBH", f[14:22])
        self.assertEqual((htype, ptype, hlen, plen, oper), (1, 0x0800, 6, 4, 1))

    def test_who_has_target_hw_is_zero(self):
        # ARP target hardware addr (tha) at eth(14) + 18 = offset 32..38
        self.assertEqual(sfas.build_frame(TIP, DST, SRC, SIP, 1)[32:38], b"\x00" * 6)

    def test_is_at_target_hw_is_dst(self):
        self.assertEqual(sfas.build_frame(TIP, DST, SRC, SIP, 2)[32:38],
                         bytes.fromhex("0242c0a89001"))

    def test_addresses_embedded(self):
        f = sfas.build_frame(TIP, DST, SRC, SIP, 1)
        self.assertEqual(f[0:6], bytes.fromhex("0242c0a89001"))   # eth dst = FCC
        self.assertEqual(f[6:12], bytes.fromhex("0242c0a890ca"))  # eth src = maint
        self.assertEqual(f[28:32], bytes.fromhex("c0a890ca"))     # arp spa = .202
        self.assertEqual(f[38:42], bytes.fromhex("c0a89001"))     # arp tpa = .1


class IpSpecTests(unittest.TestCase):
    def test_range_expansion(self):
        self.assertEqual(sfas.expand_ip_specs(["192.168.144.1-3"]),
                         ["192.168.144.1", "192.168.144.2", "192.168.144.3"])

    def test_single_passthrough(self):
        self.assertEqual(sfas.expand_ip_specs(["192.168.144.1"]), ["192.168.144.1"])

    def test_octet_over_255_exits(self):
        with self.assertRaises(SystemExit):
            sfas.expand_ip_specs(["192.168.144.250-260"])

    def test_reversed_range_exits(self):
        with self.assertRaises(SystemExit):
            sfas.expand_ip_specs(["192.168.144.9-2"])

    def test_not_an_ip_exits(self):
        with self.assertRaises(SystemExit):
            sfas.expand_ip_specs(["not-an-ip"])


class RandomTests(unittest.TestCase):
    def test_random_ip_is_ordinary_unicast(self):
        for _ in range(3000):
            a = ipaddress.ip_address(sfas.random_ip())
            self.assertFalse(a.is_multicast or a.is_loopback or a.is_reserved or a.is_unspecified,
                             "unexpected %s" % a)

    def test_random_mac_locally_administered_unicast(self):
        for _ in range(3000):
            first = int(sfas.random_mac().split(":")[0], 16)
            self.assertTrue(first & 0x02)    # locally administered
            self.assertFalse(first & 0x01)   # unicast


if __name__ == "__main__":
    unittest.main()
