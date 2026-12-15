# ITL Tilt ALS (STA 1/3/6 tilt dynos) (2026-12-08, Dizzy; UNREVIEWED)
OPEN (Zoe 2026-12-10): OC-33 slave->station map; OC-35 tilt radians + load units/signs; OC-37 slave-2 loop at Load_Cmd 0 (intentionally unloaded?).
Data path and traps: als_common.md. Dashboard "ITL Tilt ALS integration" was not found in Databricks (TBD).

## What it does
A Siemens tilt dyno motor (chiller-cooled) applies the sim tilt torque load to the tilt actuator. The load loop runs on the NI 9145 FPGA.
The load cell is an Interface REC-1K (STA1/6) or WMC-10K (STA3). [cooling.md; dynos.md; CF-561793631]

## Key signals (main.tdms.tilt__actuator; GroupName 'Tilt Actuator'). Suffix: none = 9145 slave 0, " 2" = slave 6, " 3" = slave 2 (System Path)
| Signal | Column(s) | Nominal TR19 hover |
|---|---|---|
| Sim load command (UDP) | prop3_tilt_torque_load, prop3_aero_thrust | avg 923 (651-1835); thrust avg 3311 |
| Load command (from FPGA) | 2_Load_Cmd, 2_Load_Cmd_2, 2_Load_Cmd_3 | avg -211 / -48 / 0 |
| Load feedback | 2_Load_Fdbk_A(_2,_3), 2_Load_Fdbk_B | avg -211 / -48 / 10; fdbk tracks cmd closely |
| Loop error | 2_Error(_2,_3) | avg ~0, range about +/-100 |
| PID terms | 2_PID_Output, 2_uP/uI/uD; gains 2_P/I/D/FF_gain | FF 0.94, I 2 (3 on slave 2), P=D=0 |
| Status (slave 0 only) | 2_Enable_Cmd, 2_Enable_Status, 2_TrackSP_Status, 2_Interlock_Status, 2_Overload_Status, 2_Error_Status | 1, 1, 1, 0, 0, 0 |
| Positions | Tilt_Position_1/3/6; Tilt3_PositionFdk_Degree | ~1.5 at hover (units TBD; a 1.5 rad ~ 86 deg read matches the ~90 deg tilt nominal in CF-576479484, unconfirmed) |
| Manual | Manual_Tilt_Setpoint | 0 |

## Normal vs fault indicators
- NORMAL: Enable_Status=1, TrackSP_Status=1, Interlock/Overload/Error_Status=0, Load_Fdbk tracks Load_Cmd.
- FAULT: Interlock_Status, Overload_Status or Error_Status = 1, or Enable_Status dropping. Status bits are only logged for slave 0 (likely STA1) -> TBD for STA3/6.
- Turning the lab off with DC contactors closed gives tilt state 227 and fast tilt heating (CF-561795221). TR19 E-stop on 12-07: STA3 tilt actuator high temp (Slack #integration-test-lab).
- The slave-2 ("_3") loop shows Load_Cmd 0 with feedback of about +/-30 in the reference window -> TBD whether that loop is intentionally unloaded.

## TBD
Engineering units of load channels; per-station status bits; the load-cell limit / overload threshold; the slave->station mapping (INFERRED).
