# ITL Control Surface Actuator ALS (A2, A4, R1, R3, R4, R6 dynos) (2026-12-08, Dizzy; UNREVIEWED)
Data path and traps: als_common.md. Dashboard "ITL Control Surface Actuator ALS" was not found in Databricks (TBD).

## What it does
Hinge-moment loading on each CSA from the CSA dyno cabinets (A2, A4, Ruddervator); load loop on the NI 9145 FPGA.
Futek LCB200 load cells and Renishaw MC115 encoders. The sim sends a hinge-moment command over UDP. [CF-561793631; properties_channel]

## Key signals (main.tdms.control__surface__inverter; GroupName 'Control Surface Inverter')
Loop index from System Path: "1_*" = slave 1 (A2), "1_* 2" = slave 3 (A4), "1_* 3" and "2_*" = slave 4 (R1/R3),
"1_* 4" and "2_* 2" = slave 5 (R4/R6). (Slave->surface mapping is INFERRED via CF-561793631.)
| Signal | Column(s) | Nominal TR19 hover |
|---|---|---|
| Sim hinge-moment command | A2_moment_sim_cmd (UDP TorqueLoadCommand/aileron2_hinge_moment) | -3.3..2.6 |
| Load setpoint (to FPGA) | 1_Load_SetPoint | = A2_moment_sim_cmd |
| Load command / PID out | 1_Load_Cmd..., 2_Load_Cmd..., *_PID_Output | 0 (all) |
| Load feedback | 1_Load_Fdbk_A(_2,_3,_4), 2_Load_Fdbk_A(_2) | avg 5.9 / 8.1 / 0.1 / -5.6 ; -8.4 / -4.6 |
| Gains | *_FF_gain 0.65, *_I_gain 2, P=D=0 | |
| Position (deg) | A2_PositionFbk_Degree, A4_/R1_/R3_/R4_/R6_PositionFdk_Degree | A4 ~-0.2, R1 ~1.3, R4 ~4.8; A2/R3/R6 avg ~55 (see TBD) |
| Position (calc) | Aileron_Position_2/4, Ruddervator_Position_1/3/4/6 | ~0-1.05 (A2/R3/R6 ~0.96 ~= 55 deg in rad) |
| Manual | A4_Velocity (User Channels/ManualControl_CSADyno) | ~0 |
| Fault injection relays | main.tdms.faultinjection A2, A4, R1, R3, R4, R6 | 1 = closed/normal (CONFIRMED (Zoe 2026-12-10)) |

## Normal vs fault indicators
- In the reference hover, Load_Cmd/PID_Output = 0 while the setpoint was non-zero, so CSA loading was not active. Whether that
  means the dynos were unloaded, the loop was disabled, or it is normal for this test is TBD.
- No CSA status/interlock bits are logged (unlike tilt).
- Known: CSA encoder overwrite workaround (CST-27843) can replace CSA encoder signals to the sim (Slack #itl_wp-a 2026-07-31);
  CSA "out of place" vs VFT -> Encoder reset in VeriStand (CF-561795221).

## A2/R3/R6 ~55 deg: UNEXPLAINED / OPEN (Zoe 2026-12-10)
- In TR19 hover, A2/R3/R6 read ~55 deg while A4/R1/R4 read ~0-5 deg. No explanation is stored: the earlier "test condition" reading was REMOVED per Zoe.
  The cause is not established. It is not the STA3 VP 2.1B artifact (different 9145 slaves).
## TBD
- A2/R3/R6 ~55 deg (see above; open). Do not use these positions until explained.
- Units of the load channels; the load limits; a dashboard id.
