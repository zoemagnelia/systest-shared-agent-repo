# ITL EPU ALS (propulsion dyno, STA 1/3/6) (2026-12-08, Dizzy; UNREVIEWED)
Data path, traps and the reference session: als_common.md. Dashboard "ITL EPU ALS integration" was not found in Databricks (TBD).

## What it does
A Unico-driven dyno on each EPU (STA1/3/6). VeriStand PID (Home_Built_PID_lead_64_EPU1/3/6) tracks the sim speed
command and applies torque. Measured with a Manner RF-2000-164 torque transducer. [properties_channel System Path; dynos.md]

## Key signals (main.tdms.epus / main.tdms.dyno_settings; GroupName 'EPUs' / 'Dyno_Settings')
| Signal | Column | Unit (channel prop) | Nominal TR19 hover (min/avg/max) |
|---|---|---|---|
| Sim speed command EPU3/1/6 | Speed_Command, Speed_Command_2, Speed_Command_3 | - | ~1090 / 1220 / 1232 |
| Dyno output velocity | EPU{1,3,6}_Dyno_OutPut_Velocity | RPM | 1084-1230, avg 1220 (tracks cmd) |
| Dyno output torque cmd | EPU1_Dyno_OutPut_Torque, EPU3_Dyno_OutPut_Torque, EPU6_Dyno_OutPut_Torque | "T" | avg -368 / -380 / -301 (EPU1/3/6) |
| Measured torque (transducer) | Dyno{1,3,6}_Torque_XCDR_Measured_Nm | Nm | avg 551 / 568 / 440, peaks ~2150 / 2026 / 1782 |
| PID output | Torque_Out (EPU6), Torque_Out_2 (EPU3); dyno_settings.Torque_Out (EPU1) | - | avg -420 / -527 / -510 |
| EPU1 PID gains | dyno_settings.Kp, KI | - | 16, 33 |
| Unico scaling | EPU{n}_Dyno_angular_vel_scalar / _torque_scalar | unitless | vel scalar +/-32760 (EPU6 sign is inverted) |
| Sim (IVS) speed | EPU1_UDP_velocity_to_RPM (epus), ivs_rx.EPU{1,3,6}_UDP_velocity_to_RPM | RPM | ~1220 |
| Manual mode | dyno_settings.Manual_RPM_PID_Input, ManualControl_Load_Override_Enable; epus.Manual_NaN_Override | RPM | 0 (auto) |
| Time sync | dyno_settings.Time_reference_present | bool | mostly 0 (avg 0.05) -> TBD whether that is expected |
Source query: SELECT GroupName, ChannelName, min/avg/max(Value) FROM main.tdms.all_groups WHERE GroupName IN ('EPUs','Dyno_Settings')
AND Timestamp BETWEEN '2026-12-08T01:32:00Z' AND '01:34:10Z' AND DatasetId IN (the TR19 ITL session).

## Normal vs fault indicators
- NORMAL: output velocity tracks Speed_Command within a few rpm; measured torque is positive and of the same order as the commanded magnitude.
- No explicit fault/status channel exists in the EPUs group. Unico fault codes (e.g. FAST OVERCURRENT, LOAD MARK) are
  NOT in TDMS (TBD where they log; Slack reports them from the Unico panel).
- Known equipment faults: STA6 LOAD MARK encoder failure, STA3 overspeed (CST-25977), speed-mode instability with the inertia disk. (dynos.md)

## TBD
Units of "T" torque channels and the sign convention; the overspeed/torque limits configured in the Unico (VeriStand 00.00.08 "max speed 1400"); a dashboard id.
