# gate-1 spike: can the maint PC READ BMS S2_12VoltEnableIsActive via request/response?

VERDICT: (B) TELEMETRY-ONLY (high confidence on the design evidence, NOT proven at decode level on scitl2). Nothing was pushed or written to a lab.

## Evidence
1. `BmsHighVoltageGpioExpanderStatusMessage` is a pure BMS->recorder telemetry message. Registration
   (`purple_rain_database/.../lru_interface_cmessage_registration/lru/bms.yaml`, key `eBmsHighVoltageGpioExpanderStatusMessage`)
   lists ONE destination: `fsdr`. (Other BMS messages also list `diag`/`mdaN`/`fccN`; this one does not.) No BMS
   Request/Query message exists for the GPIO expander (BMS cmessages with "Request" in the name are accelerometer self-test,
   discharge, disconnect, contactor requests - none return the expander status).
2. ACT `discover()` (`act.proto`: `Discover -> stream DeviceDescriptor`) returns identity only (IPs, serials, USID/build,
   zynq/esc/hrr descriptor). `QueryMsd` returns EEPROM/NVM member vars; `Status` is the ACT daemon state. None carry live
   cmessage telemetry fields. `cmessage_asyncio.discovery` only listens for `eProjectInfoMessage`, and its own docstring says it
   works by binding the recorder IP (.160) - same limitation as the probe.
3. Passive 8 s capture on maint-scitl2 `netA-air-jail` (192.168.144.202, `tcpdump -p`, no promisc, via `sudo -n`): the only
   inbound UDP to .202 is ~40 LRUs on port 4009 (schema: `DiagnosticInterface_FlightElement` listenPort 4009, ~1 Hz each) plus
   .35/.36 request/response flows. A switch does not forward unicast addressed to .226/.160 to the maint port.
4. Listen-only decode attempt on .202:4009 (CMessageUdpConnection + schema 61d1c05a880b3438, subscribe to
   eProjectInfoMessage / BmsHighVoltageGpioExpanderStatusMessage, 8 s): 0 messages for either - INCLUDING the eProjectInfoMessage
   control, so this run does not prove anything about 4009's content (listener/filter semantics unresolved). I did not push on.

## Not done / why
- No proof script written: there is no request/response API to prove. I did not confirm a BMS is powered/real on scitl2 (the
  question is moot for the maint PC under (B)); no S2_12VoltEnable value was read.
- Side effect to know: I copied then deleted a 1-file helper at maint-scitl2:/tmp (removed). All later calls used ssh stdin.

## Options
1. Run the listen-only probe ON the FSDR (.226) host (it IS the registered receiver); run_itl reads the output over ssh.
2. Keep gate-1 operator-confirmed (current effective behaviour: UNVERIFIED -> prompt).
3. Ask software/BMS to add `diag` (or the maint node) to the message's registration - the only way to get it onto 4009.
4. Switch port-mirror of the FSDR port to the maint PC (network change, hardware).
Drop the sim-PC probe either way.
