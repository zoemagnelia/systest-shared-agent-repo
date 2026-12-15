# Powered Data Network — Telemetry Schema Reference (Databricks)

> **Scope:** the cmessage tables in `main.hrr` that carry powered-data-network health —
> links/PHY, switch ports, PoE, message-transport statistics, powered-network power
> channels, node health, input-signal-management, and network BIT. This is the data
> Herbie (power_network_expert) actually queries. NOT motor/propulsion telemetry.
>
> **Source:** Databricks Unity Catalog, workspace `joby-aviation-main`, catalog
> `main`, schema `hrr`. Access via the host PAT at `~/.config/databricks/token.txt`
> using the Statement Execution API (`POST /api/2.0/sql/statements`), warehouses
> Serverless Starter `47ea94a44c044503` or Starter `811615f4088e6efe`.
> Schema captured 2026-12-03. Confidential — Joby internal only.

## 0. Common cmessage columns (present on nearly every table)
Every `e*message` table (and the monitor tables) shares a provenance/decoder preamble:

| column | type | meaning |
|---|---|---|
| `_date` | DATE | partition date |
| `_hrr_id` / `_hrl_id` / `_hrr_name` | STRING | recorder / log identifiers (the HRR the row came from) |
| `_pcap_timestamp` | TIMESTAMP | capture time (wall clock of the recorder) |
| `NodeIdOfOriginator` / `NetworkIdOfSender` | INT | which node/network emitted the message |
| `SynchronizedSystemTimeInMicroseconds` | LONG | synchronized network time (preferred for ordering) |
| `UtcPosixTimeInMicroseconds` | TIMESTAMP | UTC time (where present) |
| `_position_of_originator` / `_position` / `EAirframePosition` | STRING | airframe position (e.g. e1/e3/e6, lane A/B) — key for locating a fault |
| `_category_of_originator` | STRING | LRU category |
| `IsValid` | BOOLEAN | message/signal validity flag |
| `_cmesg_seqno`, `_cmesg_seqno2` | LONG/INT | per-stream sequence numbers — **gaps = dropped/lost cmessages** |
| `_cmesg_node_start_count` | LONG | increments on node restart — **a jump = node reboot/reset** |
| `_cmesg_crc` | INT | decoder CRC |
| `_ether_src/_dst`, `_ip_src/_dst`, `_udp_sport/_dport`, `_ether_vlanid` | — | L2/L3/L4 addressing for the frame |

**Diagnostic staples:** a jump in `_cmesg_node_start_count` ⇒ the node reset; a break in
`_cmesg_seqno` ⇒ frames were lost on the path; `IsValid=false` ⇒ the producer marked the
signal bad. Filter by `_position*`/`EAirframePosition` to localize, and prefer
`SynchronizedSystemTimeInMicroseconds` for cross-node ordering.

---

## 1. Link / PHY health — `eesclruportnetworkphystatusmessage` (per LRU network port)
The richest link-layer health message. Keyed by `ENetworkPortNumber`.
- **Link up/down:** `CopperPhyHasLink`, `QuadPhyQsgmiiHasLink`, `QuadPhySgmiiHasLink` (+ their `*IsValid`)
- **Link quality:** `CopperPhySignalQualityIndication` (SQI), `HasPhyHadLowSqiReset`,
  `NumberOfPhyLowSqiResets`, `NumberOfPhyLowSqiResets`, `GigPhyDebugRegisterLinkQual1..4`,
  `GigPhyDebugRegisterLinkDownLatchStat` (latched link-down events), `GigPhyDebugRegisterSqiReg1`
- **Error counts:** `CopperPhyReceiveErrorCount`, `CopperPhyTransmitErrorCount`,
  `CopperPhyReceivePacketCount`, `CopperPhyTransmitPacketCount`
- **Speed/role:** `CopperPhyIsGigabitPort`/`IsGigabitPort`, `CopperPhyIsController`
- **Thermal:** `CopperPhyTemperature`, `QuadPhyTemperature`, `QuadPhyDieTemperature`,
  `CopperPhyDieTemperature`, `NtcZone5/6Temperature`
- **Uplink resets (TTTech switch uplinks):** `UplinkTttechPortTwoResetCounter`,
  `UplinkTttechPortFiveResetCounter`, `UplinkTttechPortSixResetCounter`
- **PHY state:** `CopperPhyStatus`, `QuadPhyQsgmiiStatus`, `QuadPhySgmiiStatus`,
  `GigPhyDebugRegisterPcsStatus(2)`, `GigPhyDebugRegisterRsDecoderFrameStat2`

**Flapping link signature:** rising `GigPhyDebugRegisterLinkDownLatchStat` /
`NumberOfPhyLowSqiResets` + `HasPhyHadLowSqiReset=true` + dropping SQI. **Bad cable/connector
or thermal:** high error counts + rising PHY temperature.

## 2. Switch-port MAC statistics — `eesclruportnetworkmacstatusmessage` (per `ENetworkPortNumber`)
Frame counts + a detailed **drop taxonomy** (all `NumberReceivedFramesDropped*`):
`Policing`, `Runt`, `StartOfFrame`, `Alignment`, `Mii`, `PortEnforcement`, `InvalidFlowId`,
`Crc`, `Length`, `Unreleased`, `InvalidVlanId`, `TrafficTypeUnicast/Multicast/Broadcast`,
`UnknownFlowId`, `PortDown`, `IntegrityInternal`, `IntegrityExternal`,
`FrameCheckSequenceCrc`; plus `NumberTransmitedFramesDroppedMaximumAge`.
Throughput: `ReceiveBytes/Frames`, `TransmitBytes/Frames`, `ReceiveBytesPerSecond`,
`TransmitBytesPerSecond`.
**Use the drop reason to classify:** `Crc`/`Alignment`/`Runt` ⇒ physical-layer corruption;
`InvalidVlanId`/`InvalidFlowId`/`PortEnforcement` ⇒ config/routing; `MaximumAge` ⇒
congestion/scheduling; `IntegrityInternal/External` ⇒ integrity-check failures.

## 3. Host-port network status — `eescinternalhostportnetworkstatusmessage`
Host-side frame accounting with drop reasons: `ReceiveFramesMemoryDroppedCount`,
`...PortLookupDroppedCount`, `...MacDroppedCount`, `...SizeDroppedCount`,
`...FrameFormatDroppedCount`, `...AlignmentDroppedCount`, `...CrcDroppedCount`,
`...MiiDroppedCount`, `...CriticalTrafficFramesDroppedCount`,
`...FrameCheckSequenceCrcDroppedCount`, `ReceiveFramesDroppedCount`,
`TransmitFramesDroppedCount`; plus `ReceiveHostFrames`/`TransmitHostFrames`, `IsValid`.

## 4. PoE (Power-over-Ethernet) — port power & traffic
- `epoeportpowermessage`: `EPort`, `PortVoltage` (FLOAT), `PortCurrent` (FLOAT), `IsValid` —
  **is the port actually delivering power?**
- `epoeporttrafficmessage`: `EPort`, `LinkStatus` (INT), `PacketsPerSec`, `MbPerSec`, `IsValid`
- `epoestatusreportphylinkmessage`: `LinkStatus` (ARRAY), `ValueToggled` (ARRAY) —
  **`ValueToggled` flags link flaps since last report (array over ports).**
- Supporting: `epoebusconvertermodulestatus/fault/power/temperature`,
  `epoepowersourcingequipmentportstatusmessage`, `epoeswitchtemperaturemessage`.

## 5. Message-transport Ethernet statistics (the end-to-end pub/sub health)
`emessagetransportethernetstatisticsmessage` (per `TenantId`/`TenantName`):
- **Loss/ordering:** `ReceiveBufferPacketLossPercent`, `ReceiveBufferDroppedPacketCount`,
  `ReceiveBufferOutOfSequencePacketCount`, `ReceiveBufferDuplicateSequenceNumberPacketCount`,
  `ReceiveBufferDetectedNodeResetCount`, `ReceiveBufferOutOfSequenceStartupPacketCount`
- **Integrity:** `ReceiveBufferCyclicRedundancyCheckFailurePacketCount`,
  `...MajorVersionMismatch...`, `...MinorVersionMismatch...`, `...SchemaMismatch...`,
  `...InvalidUnpackedMessageSize...`, `...OutOfBoundsMessageIdReceived...`
- **Throughput:** `BytesRxPerSecond`, `BytesTxPerSecond`, `SendTotalPacketCount`,
  `SendTimeoutExpiredPacketCount`, `SendMessagePackFailureCount`
- `SequenceCheckingEnabled` tells you whether sequence stats are meaningful.

### 5b. Redundant transport (Blue/Green redundancy) — `eredundantmessagetransportethernetstatisticsmessage`
All of §5 **plus explicit per-network A/B fields** = the Blue/Green redundancy health:
`NetworkAProcessedPacketCount`, `NetworkBProcessedPacketCount`,
`NetworkADiscardedPacketCount`, `NetworkBDiscardedPacketCount`,
`NetworkARxPacketLossPercent`, `NetworkBRxPacketLossPercent`,
`NetworkABytesRx/TxPerSecond`, `NetworkBBytesRx/TxPerSecond`,
`SequenceNumbersOutOfSyncCount`.
**This is the primary place to see one network (Blue or Green) degrading while the other
carries traffic** — compare A vs B loss% and discarded counts. Healthy redundancy: one net's
discarded ≈ the other's processed (duplicate elimination). A rising loss% on one side only ⇒
that physical network is degraded; rising on both ⇒ a shared/source problem.
Related transport stats: `eudptransportethernetstatisticsmessage`,
`exylemtransportstatisticsmessage`, `exylemtransportredundantnetworkstatisticsmessage`,
`esharedmailboxtransportstatisticsmessage`, `eintercorecommunicationsstatisticsmessage`,
`ecancommunicationstatisticsmessage`.

## 6. Powered-network power channels (the "powered" half — DC power to network nodes)
- `epowerednetworkchannelstatusmessage` (per `EAirframePosition`): `EFetState`,
  `EEnergizedState`, `EBatteryPackState`, `ELastPrechargeFailureReason`,
  `PrechargeFailureCount`, `LastPrechargeFailureUptimeInMilliseconds`, `PowerDownIsCommanded`
- `epowerednetworkchannelvoltagemessage`: `PoweredNetworkChannelVoltage` (+IsValid)
- `epowerednetworkchannelcurrentmessage`: `PoweredNetworkChannelCurrent` (+IsValid)
- Supporting: `epowerednetworkchannelprechargedebugmessage`,
  `epowerednetworkchannelemulatorstatus/control`,
  `ebmsemulatorpowerednetworkchannelinterlockmessage`,
  `epowerednetworkchannelcommandmessage`.
**Precharge failures** (`ELastPrechargeFailureReason`, rising `PrechargeFailureCount`) and a
channel not reaching `EEnergizedState` are the usual power-side faults; correlate a node going
dark on the network (§1/§7) with its channel voltage/energized state here.

## 7. Node & comms health
- `euserinterfacenodehealthstatusmessage`: `ENodeHealthStatus` (ARRAY over nodes) — the
  quick "which nodes are healthy" snapshot.
- `einputsignalmanagementcommunicationsinvalidcountermessage` (ISM — the consumer-side
  voting layer): `EAlgorithmName`, `EControllableElement`, `Channel1InvalidCounter`,
  `Channel2InvalidCounter`, `Channel3InvalidCounter` (ARRAYs). **Rising invalid counters on
  one of the three channels = that source/path is being rejected by the voter** (ties network
  health to control-signal availability — the "input signal management" from training Module 2).
- `ecommunicationcontractmessage`, `eescconsolidatedlruportnetworkmacmessage`,
  `emissiondisplayrdcmonitormessage`, `emissiondisplayrdcsignalsmessage` (RDC monitoring).
- OS/interface level: `hrrmonitornetworkinformation` (per `NetworkInterfaceName`): `RxBytes`,
  `RxPackets`, `RxErrors`, `RxDrops`, `TxBytes`, `TxPackets`, `TxErrors`, `TxDrops`.

## 8. Network BIT (built-in test)
- `enetworkpbitcommandmessage`: `ECommand`, `EControllableElement`, `RemoteBit`,
  `EConfigurationCommand`, `EAirframePosition` — power-on / commanded network BIT.
- General BIT: `ebuiltintestreportmessage`, `econtinuousbuiltintestreportmessage`.

---

## 9. Full relevant table inventory (main.hrr, 246 matched on net/node/cmessage/rdc/bus/port/switch/comm/pdif)
Primary diagnostic set (above) plus notable others:
- Powered-network channel: `epowerednetworkchannel{status,voltage,current,command,prechargedebug,emulatorcontrol,emulatorstatus}message`, `ebmsemulatorpowerednetworkchannelinterlockmessage`
- ESC switch/port: `eescconsolidatedlruportnetworkmacmessage`, `eesclruportnetwork{mac,phy,phydebug}statusmessage`, `eescinternalhostportnetworkstatusmessage`, `eescconsolidatedequipmentporterrorstatisticsmessage`, `eescnetworktestefusecommandrequestmessage`, `eesceightswitchflightcontrolcomputercommunicationcontractmessage`, `eescsixswitchavionicsportpowerstatusmessage`, `eescconsolidatedavionicsportpowermessage`, `eescequipmentportpower{,status}message`, `eescavionicsportpowerstatusmessage`, `eescbusconvertermodulestatusmessage`
- PoE: `epoe{portpower,porttraffic,switchtemperature}message`, `epoebusconvertermodule{status,fault,powerstatus,temperature}message`, `epoepowersourcingequipmentportstatusmessage`, `epoestatusreportphylinkmessage`
- Transport stats: `emessagetransportethernetstatisticsmessage`, `eredundantmessagetransportethernetstatisticsmessage`, `eudptransportethernetstatisticsmessage`, `exylemtransport{,redundantnetwork}statisticsmessage`, `esharedmailboxtransportstatisticsmessage`, `eintercorecommunicationsstatisticsmessage`, `ecancommunicationstatisticsmessage`, `einceptorsentcommunicationstatisticsmessage`
- Node/comms/health: `euserinterfacenodehealthstatusmessage`, `einputsignalmanagementcommunicationsinvalidcountermessage`, `ecommunicationcontractmessage`, `ediagnosticportwatchdogmessage`, `hrrmonitornetworkinformation`, `emissiondisplayrdc{monitor,signals}message`
- BIT: `enetworkpbitcommandmessage`, `ebuiltintestreportmessage`, `econtinuousbuiltintestreportmessage`
- cmessage raw: `all_cmessages`, `all_cmessages_2026_10`, `all_cmessages_variant`

### Query tips
- Window by `SynchronizedSystemTimeInMicroseconds` (or `_pcap_timestamp`/`UtcPosixTimeInMicroseconds`), filter `_hrr_name`/`_hrr_id` to the recorder for the lab/run, and `EAirframePosition`/`_position_of_originator`/`ENetworkPortNumber`/`EPort` to the location.
- For "did a node drop?": watch `_cmesg_node_start_count` jumps and `euserinterfacenodehealthstatusmessage.ENodeHealthStatus`; corroborate with PHY `*HasLink` and PoE `PortVoltage`.
- For "is Blue or Green degraded?": `eredundantmessagetransportethernetstatisticsmessage` NetworkA vs NetworkB loss%/discarded.
- For "lost messages on a path?": transport `ReceiveBufferPacketLossPercent`/`...DroppedPacketCount`/`...OutOfSequence...`, and `_cmesg_seqno` gaps.
- Reference/baseline signatures must come from PASSED cases, never failed ones.

> **Dashboard linkage:** this `main.hrr` schema IS the data behind the primary Grafana dashboard
> (LABS-DI `hrr JAS4-1 sst` datasource). Recorder -> lab/net/catalog mapping lives in
> `main.hrr_recorders_info.hrr_recorders_info`. See knowledge/network_dashboard.md.
