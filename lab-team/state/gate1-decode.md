# gate-1: offline decode of S2_12VoltEnableIsActive from the SCITL2 FSDR capture

RESULT: YES - readable. Offline, read-only (only `ssh itl.service@10.1.187.202` to read /tmp/scitl2_bms_cap.pcap and run python there;
no lab traffic, no pushes, no tuning writes). Decoder: `decode_bms_from_pcap.py` (branch feature/gate1-decode-bms-pcap, not pushed).

## 1. Values (capture of 15 s, schema USID 61d1c05a880b3438, decoder lib 2.1.10 / shim 2.1.19)
78,211 datagrams -> 1,285,322 messages decoded, 0 decode errors, 4 BmsHighVoltageGpioExpanderStatusMessage senders:

    PROBE: position=e1A valid=True S2_12VoltEnableIsActive=True (n=15 first_t=0.16s last_t=14.16s max_gap=1.02s src=192.168.144.10)
    PROBE: position=e2A valid=True S2_12VoltEnableIsActive=True (n=14 first_t=0.98s last_t=13.97s max_gap=1.01s src=192.168.144.11)
    PROBE: position=e3A valid=True S2_12VoltEnableIsActive=True (n=15 first_t=0.46s last_t=14.45s max_gap=1.01s src=192.168.144.12)
    PROBE: position=e4A valid=True S2_12VoltEnableIsActive=True (n=15 first_t=0.47s last_t=14.48s max_gap=1.01s src=192.168.144.13)

All 59 messages were valid=True and S2_12VoltEnableIsActive=True (no flips in the window) = the 12V Always-On was ACTIVE when captured,
i.e. the pre-push baseline. EAirframePosition is the EPosition enum (raw 26/29/32/35 -> e1A/e2A/e3A/e4A; resolved by the script).
Only the last digit of the name is the BMS number, which is exactly what run_itl's parse_bms_12v_verdict reads (checked with its own
function: 4x active -> STILL_ACTIVE, 4x False -> VERIFIED, 3 of 4 -> UNVERIFIED).

## 2. The working recipe (raw 1771 UDP payload -> fields)
1. pcap datalink is 276 (LINUX_SLL2): link header = 20 bytes; buf[0:2]==0x0800 then `dpkt.ip.IP(buf[20:])`; keep UDP dport 1771.
   (script also handles Ethernet=1 and SLL=113.)
2. USID = payload[2:10].hex() (payload starts b'J\x01'); `shape = CMessageShapeCpp.from_version(schema_hash=usid)`; `shim = shape.decoder_shim_obj`
   (a StreamerDecoderShim; this fetches/loads the per-USID decoder lib, same as the asyncio path).
3. Per datagram: `shim.start_new_buffer(payload)` then loop `shim.get_next_cmessage()` until `EndOfPcapBufferException`. A datagram holds
   several cmessages (~16 per datagram on average here). Each result is a ctypes struct: `.name`, `.EAirframePosition`,
   `.GpioExpanderStatusIsValid`, `.S2_12VoltEnableIsActive`. Match on `.name == 'eBmsHighVoltageGpioExpanderStatusMessage'`.
4. Position names: `dict(enumerate(shape.decoder_shim_obj.sys_enums_obj.get_enum_symbols('EPosition')))`.
Run: `ssh itl.service@<maint> '~/venvs/itl_venv/bin/python - --pcap /tmp/x.pcap' < decode_bms_from_pcap.py` (5 s for the 111 MB file).

Why the two earlier attempts failed:
- KeyError 'CmsHighVoltage...': `cmesg_by_name` calls `normalize_cmessage('C', name)`, which REPLACES the first character, so the name must be
  passed WITH its `e` prefix (`eBmsHighVoltageGpioExpanderStatusMessage`); I reproduced the exact KeyError with the un-prefixed name.
- Loopback/`subscribe('*')` replay got 0: not root-caused (I bypassed asyncio). Probable causes are the subscription/source-endpoint gating in
  `CMessageBroker.receive_bytes` (it drops datagrams when no subscription matches the source) and that `'*'` is not the ANY_MESSAGE constant.
  The direct streamer path above needs none of that. Also `shape.values()` returns yaml dicts, not names (hence "0 names").

## 3. Production viability for gate-1: workable
- Cadence: each BMS publishes the message about once per second (n=14-15 in 15 s, max gap 1.02 s, slowest first sighting 0.98 s). A 3 s capture
  catches >= 1 message per BMS with margin; recommend 5 s (>= 4 msgs per BMS) so one lost datagram never gives UNVERIFIED.
- Volume: the whole 1771 stream is ~7 MB/s (106 MB payload in 15 s), but the four BMS sources are only 3,977 datagrams / 5.7 MB per 15 s
  (~0.4 MB/s). Capture with a source filter, e.g. `tcpdump -i any -s 0 -w f.pcap 'udp and dst port 1771 and (src host A or src host B ...)'`
  -> ~2 MB for 5 s. Do NOT truncate with -s: the decoder CRC-checks every datagram.
- Caveats: (a) the capture must be taken on a host that actually sees FSDR-bound traffic (the sample came from the recorder/FSDR side; the maint
  PC's own interface does NOT see it - verified earlier); that host + ssh creds are outside what I touched. (b) BMS source IPs are per-lab
  (.10-.13 on SCITL2) and must come from lab config. (c) Validate on a lab that has actually had the 12V disable pushed: this capture only proves
  the READ and the baseline (True); I have no sample of the False state. (d) tcpdump needs root/sudo on the capture host.
- Flow: capture 5 s on FSDR host -> scp to maint -> `decode_bms_from_pcap.py` -> its PROBE lines feed run_itl's existing parse_bms_12v_verdict
  unchanged (VERIFIED needs all four positions valid=True and active=False).
