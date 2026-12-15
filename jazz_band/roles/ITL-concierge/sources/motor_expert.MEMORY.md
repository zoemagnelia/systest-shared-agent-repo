#Motor_expert Memory

Durable facts motor_expert accumulates across tasks. The agent appends its own
learnings here and must self-record them, so future tasks start from what it
already knows.

## Textbooks ingested (2026-11-30)
- electric-motors.pdf = "Electric Motors and Control Systems", Petruzella (tag EM), 298 pp.
- industrial-motor-control.pdf = "Industrial Motor Control", 7th ed., Herman (tag IMC), 578 pp.
- Compact key facts below; full merged, source-tagged notes (~870 bullets) in ./knowledge/:
  motors.md, starting_protection.md, controls_sensors_plc.md, drives_power_electronics.md
- Caveats: NEC values are from older code editions (book cites NEC 2011) - verify against current code.
  Items marked "(inferred, not in book)" are ingestion-time arithmetic. Book inconsistencies are flagged in ./knowledge/
  (e.g. EM Ex 5-6 hp/voltage mismatch, EM Ex 5-7 voltage mismatch, LED resistor example ignores Vf: 600 vs ~515 ohm,
  EM vs IMC disagree on wye-delta starting torque: 60% vs ~1/3).

# Motors and machines

### Basics
- N = 120 f / P; 60 Hz: 3600/1800/1200/900 rpm (2/4/6/8 pole); slip % = (Ns-N)/Ns x 100, ~2-3% at FL. (EM Ch5 p.102; IMC Ch41 p.317)
- hp = torque(lb-ft) x rpm / 5252; 1 hp = 746 W. (EM Ch5 p.91; IMC Ch47 p.377)
- Swap any two line leads to reverse a 3-phase motor (NEMA: L1/L3). (EM Ch2 p.30; IMC Ch29 p.213)
- LR current ~6x FLC (up to ~20x first half-cycle); starting torque scales with V^2. (EM Ch5 p.105; IMC Ch36 p.279)

### DC motors
- Leads: A1/A2 armature, S1/S2 series, F1/F2 shunt; shunt = many turns fine wire, series = few turns heavy. (EM Ch2 p.25; IMC Ch32 p.249)
- Ohmmeter ID: shunt field high R; series field and armature low R (armature erratic when shaft turned). (IMC Ch32 p.249; EM Ch5 TS1 p.134)
- Reverse armature OR field, never both; compound: reverse armature only; series motor does not reverse by swapping supply polarity. (EM Ch5 p.95; IMC Ch32 p.251)
- Series motor runs away unloaded; never run uncoupled. (EM Ch5 p.93; IMC Ch32 p.250)
- CEMF = V - Ia*Ra; inrush at start limited only by low Ra. (EM Ch5 p.96)
- Below base speed lower armature V (constant torque); above base weaken field (constant hp). (EM Ch5 p.98; IMC Ch32 p.248)
- Loss of field = overspeed; field-loss relay is a current relay, replacement must match current rating. (EM Ch5 p.99; IMC Ch33 p.259)
- Dynamic braking: armature across resistor, shunt field stays on; weakens at low speed, cannot hold load. (EM Ch8 p.205; IMC Ch43 p.340)
- DC drive cannot be bypassed to run across the line; AC starter is not a substitute for DC starter. (EM Ch10 p.258; Ch8 p.209)
- Brush arcing causes: worn brushes, off neutral, dirty commutator, overload, winding faults; commutator should be polished brown. (EM Ch5 p.129, 132)

### Induction / wound-rotor / synchronous
- Design B = standard; C = high starting torque (pumps); D = high slip, max starting torque (cranes). Design letter is not the code letter. (EM Ch5 p.104; IMC Ch47 p.385)
- Torque terms: LRT, pull-up, breakdown (200-300% FLT), full-load. (EM Ch5 p.120)
- Single-phasing: motor keeps running, remaining current rises (EM nearly 2x; IMC ~173%), overheats, won't start. (EM Ch5 p.105; IMC Ch12 p.124) [books differ on multiplier]
- Voltage unbalance: NEMA max 1%, act at 2%, never >5%; heat rise ~2 x %^2; current unbalance 6-10x voltage unbalance. (EM Ch5 p.127; IMC Ch12 p.125)
- Wound-rotor: highest starting torque per amp; lower external R = higher speed; starting resistors lower wattage than speed resistors. (EM Ch5 p.107; IMC Ch44 p.350-353)
- Rotor frequency = slip x line frequency. (IMC Ch44 p.354)
- Synchronous: starts on amortisseur winding, DC applied near sync speed; never start with excitation on; overexcited = leading PF. (EM Ch5 p.107; IMC Ch45 p.358)
- Consequent-pole: constant torque if series-delta is low speed, constant hp if series-delta is high speed. (EM Ch5 p.106; IMC Ch41 p.318)

### Single-phase
- Start winding drops out at ~75% speed or burns. (EM Ch5 p.109; IMC Ch36 p.280)
- Reverse by swapping start OR run winding leads, never both. (EM Ch2 p.27; IMC Ch29 p.215)
- Capacitor-start ~80-90 deg shift (EM 80, IMC ~90); >2x starting torque. (EM Ch5 p.111; IMC Ch36 p.281) [books differ]
- PSC: no switch, low starting torque, reversible; start cap electrolytic (short duty), run cap oil-filled. (EM Ch5 p.112-113)
- Hermetic motors use current/potential/PTC relays, not centrifugal switch; PTC needs 2-3 min cool-down. (IMC Ch36 p.282-284)
- Centrifugal switch stuck open = hum, no start unless hand-spun. (EM Ch5 p.110)

### Stepper / servo / BLDC
- Stepper: steps per pulse, open loop, holds position; do not bench-test by direct power. (EM Ch4 p.84, 86)
- 1.8 deg/step = 200 steps/rev; half step 0.9 deg. (IMC Ch35 p.271-272)
- Servo = closed loop with encoder (position) or tach (speed). (EM Ch4 p.84)
- BLDC: 3-phase stator, PM rotor, 3 Hall sensors, needs electronic drive. (EM Ch4 p.85)

### Nameplate and ratings
- Carry rated hp at nameplate V +/-10%; 460 V = 414-506 V. (EM Ch2 p.32)
- 115 V-connected dual-voltage motor on 230 V burns up; 230 V connection on 115 V overheats. (EM Ch2 p.32)
- Insulation: A 105, B 130, F 155, H 180 C; ambient 40 C; replace with same or higher class. (EM Ch2 p.33; IMC Ch47 p.386)
- Service factor: hp x SF; don't run continuously in SF range. (EM Ch2 p.34; IMC Ch47 p.384)
- Code letter = LR kVA/hp; LR I = kVA/hp x hp x 1000/(1.732 V). Code J 15 hp 480 V ~135.5 A. (EM Ch5 p.117; IMC Ch47 p.385)
- Frame digits/4 = shaft height in inches (143T = 3.5 in); match frame on replacement. (IMC Ch47 p.379; EM Ch5 p.118)
- Enclosures: ODP, TEFC, TENV, EXP; IP54 = std TEFC. (EM Ch5 p.121; IMC Ch47 p.380)
- Premium efficiency 2-8% better; PF drops below ~75% load. (EM Ch2 p.35)

### Lead ID / dual voltage
- 9-lead wye: high = tie 4-7, 5-8, 6-9; low = L1-T1&T7, L2-T2&T8, L3-T3&T9 with 4-5-6 tied. (EM Ch2 p.29; IMC Appendix p.544)
- Lost tags: find wye centre (T7-T8-T9), energize 240 V, ~140 V = subtractive (T1 on T7), ~360 V = additive. (IMC Appendix p.545)
- Wye-delta needs all six leads; overload heaters sized FLA/1.732. (IMC Ch39 p.301, 307)
- Part-winding: ~65% LR current, 50% LR torque; wrong second-winding lead order = very high current. (EM Ch8 p.194; IMC Ch40 p.311)
- Delta-connected dual-voltage motors unsuitable for part-winding start. (IMC Ch40 p.313)

### Selection / installation
- Gear drives need soft start; high inertia needs high starting torque, low inrush; synchronous gives PF correction. (IMC Ch1 p.3)
- Load types: constant torque, variable torque, constant hp, high inertia. (EM Ch5 p.119)
- Limit ~150 start-seconds/day; accel <= ~20 s for <=200 hp. (EM Ch5 p.129)
- Inverter-duty motor: better insulation, separate blower; VFD spikes up to ~1600 V; keep leads short. (EM Ch5 p.116; IMC Ch46 p.370-371)
- Shaft voltage damages bearings (EDM fluting): ground frame, use shaft grounding ring. (EM Ch5 p.126)
- Over-greasing ball bearings overheats and contaminates windings. (EM Ch5 p.126)
- Misalignment is the top vibration/bearing failure cause. (EM Ch5 p.123)
- Conductor >= 125% of NEC table FLC (430.22); overload from nameplate FLA, 115% or 125% (IMC) vs "<=125%, 140% max" (EM). (EM Ch5 p.127; Ch8 p.183; IMC Ch47 p.394) [books differ]
- Frame tied to EGC; 120 V frame-to-ground on 208 V motor = energized frame. (EM Ch1 p.7, 12)

### Maintenance / troubleshooting
- Megger minimum 1.5 Mohm at <=600 V; disconnect drive-fed motors first. (EM Ch5 p.129; Ch9 p.236)
- Overheating checklist order: ambient, size, starts, dirt/airflow, current, load, bearings, rubbing, voltage. (EM Ch5 p.132)
- Current check at relay: balanced near FLA = OK; uniformly high = overload; two high = shorted winding. (IMC Ch49 p.424-426)
- Won't start: voltage in/out of OCPD, overload, terminal V within 10%, shaft by hand, winding ohms. (EM Ch5 p.130)
- Single-phase caps fail from frequent starts (>~20/h) or slow acceleration. (EM Ch5 p.131)
- Ohmmeter finds open coil but generally not shorted coil. (IMC Ch49 p.426)

### Transformers
- Turns ratio = Vp/Vs = Is/Ip; 3-ph kVA = I x E x 1.73/1000. (EM Ch3 p.49-52)
- Polarity: additive 132 V vs subtractive 108 V on 120/12 test. (EM Ch3 p.53)
- Delta: line I = 1.73 phase I; wye: line V = 1.73 phase V. (EM Ch3 p.55)
- Never open a CT secondary under load. (EM Ch3 p.57-58)
- Control transformer: parallel H1-H3/H2-H4 for 240 V; series H2-H3 for 480 V. (IMC Ch6 p.76; EM Ch3 p.54)
- Ground control secondary on L2 (coil common) side. (EM Ch2 p.20; Ch3 p.54)
- Control transformer fusing: primary up to 500% (<2 A), secondary 167%. (IMC Ch6 p.80)
- Transformer rated in VA; max secondary I = VA/V. (IMC Ch6 p.78)

# Starting, stopping and protection

### Starters and control
- Starter = contactor + overload relay; contactor has no OL; for loads >15 A. (EM Ch6, p.135; IMC Ch5, p.67)
- 2-wire control = low-voltage release (auto restart), 3-wire = low-voltage protection (manual restart). (EM Ch2, p.37-38; IMC Ch18, p.162-166)
- Starts in parallel, stops (NC) in series. (EM Ch2, p.18; IMC Ch28, p.206)
- Manual starters auto-restart on power return: unsafe for saws/lathes. (EM Ch8, p.188; IMC Ch3, p.28)
- Control transformer: ground L2/coil-common side, switch hot leg; else ground fault starts motor. (EM Ch2, p.20; Ch8, p.185)
- Dual-primary xfmr: series for 480 V, parallel for 240 V. (EM Ch3, p.54; IMC Ch6, p.76)
- Control xfmr fuse (430.72C): primary up to 500% if <2 A, secondary 167%. (IMC Ch6, p.80)
- Use field starter aux contact as PLC seal-in; NC stop programmed XIC; no auto restart after OL reset. (EM Ch10, p.266; IMC Ch52, p.448)

### NEMA vs IEC
- NEMA AC sizes (A): 00=9, 0=18, 1=27, 2=45, 3=90, 4=135, 5=270, 6=540, 7=810, 8=1215; pick larger. (EM Ch6, p.145)
- NEMA hp @460 V: 00=2, 0=5, 1=10, 2=25, 3=50, 4=100, 5=200, 6=400, 7=600, 8=900; non-plug/jog. (IMC Ch5, p.69)
- NEMA hp @230 V: 00=1.5, 0=3, 1=7.5, 2=15, 3=30, 4=50, 5=100. (IMC Ch5, p.69)
- IEC is 30-70% smaller, rated by category (AC-1/3/4, DC-1/2/3/5); upsize 1-2 sizes in practice. (EM Ch6, p.146; IMC Ch5, p.68)
- IEC AC-3 = running motor break, AC-4 = plugging/inching, 5-8x In. (EM Ch6, p.146)
- Plugging/reversing >5/min: derate to next larger starter. (EM Ch8, p.204)
- NEMA-to-IEC IP: 4/4X=IP56, 12=IP52, 3R=IP14; not reversible. (EM Ch6, p.147)
- NEMA enclosures: 1 general, 3R rain, 4/4X washdown/corrosion, 7 gas, 9 dust, 12 dust/drip. (EM Ch4, p.62)

### Coils, contacts, arc/surge suppression
- Coils must work at 85-110% rated V; overvoltage causes bounce, undervoltage causes unsealed burnout. (IMC Ch5, p.61; EM Ch6, p.140)
- AC coil inrush 5-20x sealed; unseated armature burns coil; DC coil limited by R. (EM Ch6, p.140; IMC Ch5, p.74)
- AC and DC coils not interchangeable. (EM Ch6, p.140)
- Broken shading coil = loud buzz. (EM Ch6, p.141)
- Coil spikes: RC across AC coil, MOV (~140 V on 120 V), reverse diode on DC coil. (EM Ch6, p.141; IMC Ch1, p.7-9)
- Diode installed forward-biased shorts the coil. (EM Ch9, p.213)
- Do not file silver contacts; arcing erosion dominates wear. (EM Ch6, p.142)
- DC arcs do not self-extinguish: blowout coils, arc chutes; AC starter on DC duty inadequate. (EM Ch6, p.143; EM Ch8, p.209; IMC Ch5, p.62)
- Vacuum contactors for frequent/heavy duty and medium voltage. (EM Ch6, p.144; IMC Ch5, p.64)
- Solid-state: SCRs fail shorted; RC snubber for dv/dt. (EM Ch6, p.149; Ch9, p.226)

### Overloads and protection
- Fuses/breakers protect circuit; OL protects motor; breaker will not catch 150% overload. (IMC Ch4, p.35; EM Ch6, p.152)
- Inrush ~20x first half-cycle, 4-8x for seconds; LRC ~6x FLC. (EM Ch6, p.151; Ch8, p.187)
- Trip class 10/20/30 = trip in 10/20/30 s at 600% FLA. (EM Ch6, p.153)
- Thermal OL heaters: solder pot cool 2-3 min; heater chart for 115%, next size for 125%. (IMC Ch4, p.37-39)
- Replace all three heaters if one opens. (EM Ch6, p.155)
- Thermal OL ambient-sensitive; bimetal dial 85-115%; magnetic OL not. (IMC Ch4, p.40, 43)
- Electronic OL: CT-based, phase-loss, class selectable, ambient-insensitive. (EM Ch6, p.156)
- Three-phase needs all three OL elements; 1 sensor OK for 1-ph/DC. (EM Ch8, p.183; IMC Ch4, p.41)
- Troubleshoot OL trips: compare per-phase amps to FLA; unequal = winding fault. (IMC Ch49, p.424-426)
- Manual reset unless restart harmless. (IMC Ch4, p.40; EM Ch2, p.35)

### NEC 430 sizing
- Conductors: 125% of TABLE FLC (430.247-.250), 60/75 C column per 110.14(C). (EM Ch5, p.126; IMC Ch47, p.391)
- Overload: nameplate FLA x125% (SF>=1.15 or rise<=40 C) else 115%; up to 140% if no start. (IMC Ch47, p.394; EM Ch8, p.183)
- SC/GF device %FLC (design B): inverse breaker 250, dual-element 175, non-TD fuse 300, instantaneous 800. (IMC Ch47, p.396; EM Ch8, p.183)
- Fallback if start fails: dual-element 225%, inverse breaker 400%. (IMC Ch47, p.396)
- Feeder: 125% largest + sum others; device = largest branch device + others FLC. (EM Ch8, p.181; IMC Ch47, p.405)
- Disconnect >=115% FLC, in sight <=50 ft. (EM Ch8, p.185; Ch1, p.10)
- LRA = kVA/hp x hp x 1000/(1.732 V); code letter differs from design letter. (IMC Ch36, p.279; Ch47, p.404)
- Synchronous table FLC x1.1 (90% PF), x1.25 (80% PF). (IMC Ch47, p.390)

### Starting methods
- Reduced V: torque ~V^2 (50% V = 50% I, 25% torque). (IMC Ch36, p.279)
- Autotransformer taps 50/65/80%: best torque per line amp; closed transition large sizes. (IMC Ch38, p.294; EM Ch8, p.191)
- Wye-delta: 1/3 current and torque; six leads; S and 2M interlocked; ~1 s delay avoids race. (IMC Ch39, p.300-305; EM Ch8, p.192)
- Wye-delta OL heaters sized FLA/1.732. (IMC Ch39, p.307)
- Part-winding: ~65% LRC, ~50% LR torque, second winding after ~2 s; light loads; OL = half FLA per winding. (EM Ch8, p.194; IMC Ch40, p.311-313)
- Resistor/reactor start: time-delay shorting; reactor current rises exponentially. (IMC Ch37, p.287-290)
- Soft starter: ramp 2-30 s, current limit 200-400%; not a VFD. (EM Ch8, p.195; Ch10, p.250)
- Open vs closed transition: closed = less disturbance. (EM Ch8, p.195)
- Wound-rotor: lowest-hp starting current per torque, steps by timers. (IMC Ch44, p.350; EM Ch5, p.107)
- Synchronous: start on damper winding; apply DC near sync speed. (IMC Ch45, p.358; EM Ch5, p.107)
- DC: series armature resistors by timer; field-loss relay mandatory. (EM Ch8, p.196; IMC Ch33, p.259)

### Reversing, jogging, braking, multispeed
- Reverse by swapping two leads; one OL, two contactors, interlock mechanical + NC aux. (EM Ch8, p.198; IMC Ch29, p.213-218)
- Split-phase: swap start OR run leads, not both. (IMC Ch29, p.215; EM Ch2, p.27)
- DC reversal: reverse armature; series motor not reversed by supply polarity swap. (EM Ch5, p.95; IMC Ch32, p.251)
- Jog: use CR seal-in so jog cannot latch. (IMC Ch30, p.227)
- Plugging: zero-speed switch; timed plugging risks stop short or reversal. (IMC Ch43, p.346; EM Ch8, p.204)
- DC injection braking: timer-limited, AC/DC contactors interlocked. (EM Ch8, p.206; IMC Ch43, p.342)
- DC dynamic braking: armature across resistor, field on. (EM Ch8, p.205; IMC Ch43, p.340)
- Friction brakes spring-set, fail-safe. (IMC Ch43, p.338; EM Ch8, p.206)
- Consequent-pole: 2:1; series-delta low = constant torque. (EM Ch5, p.105; IMC Ch41, p.318)

### Relays, timers, phase protection
- SSR: optoisolated, zero-switch for R loads, fails shorted, heat sink. (EM Ch7, p.163-166; IMC Ch5, p.58)
- On-delay vs off-delay; electronic off-delay needs constant power plus trigger. (EM Ch7, p.168; IMC Ch7, p.91-92)
- Derate relay contacts: lamps 20%, inductive 50%. (EM Ch7, p.162)
- Single-phasing: ~1.73x line current, will not start. (IMC Ch12, p.124; EM Ch5, p.105)
- Voltage +/-10% NEMA; unbalance <=1%, act >=2%, never >5%; heat ~2x(%)^2. (EM Ch5, p.127; IMC Ch12, p.125)
- Phase monitor relays cover loss, unbalance and reversal. (IMC Ch12, p.125; EM Ch2, p.30)

# Control circuits, sensors and PLCs

### Safety / codes
- 1 mA perceptible, 10 mA can't let go, ~100 mA for >=1 s fatal; GFCI trips ~5 mA; >30 V dangerous; 60 Hz AC 3-5x worse than DC. (EM Ch1, p.2-3)
- LOTO: open disconnect, personal lock, release stored energy, live-dead-live check; check-test-check meter on known source. (EM Ch1, p.9-10; IMC Ch49, p.421)
- Stand to side of MCC door; arc-fault energy lethal at 30 ft. (IMC Ch5 p.70; Ch49 p.420)
- Disconnect >=115% FLC, in sight (<=50 ft); control circuit must drop when disconnect opens (430.74). (EM Ch8, p.185-186)
- Earth is not a fault return path; frame must be tied to EGC. (EM Ch1, p.7)
- NEC is not law until locally adopted; local code supersedes. (IMC Ch1, p.3-4)

### Drawings / conventions
- Ladder: contacts left, loads right, every rung needs a load; OL NC contact is the exception (right of coil). (EM Ch2, p.15-18)
- Contacts drawn de-energized; coil energizing flips all its same-label contacts. (IMC Ch2, p.19-20)
- Start in parallel, stop in series. (EM Ch2 p.18; IMC Ch28 p.206)
- Dashed line = mechanical link, not a wire. (EM Ch2 p.19; IMC Ch2 p.12)
- Wire numbers: common wires share a number; number changes across each component; enables point-to-point voltage checks. (EM Ch2 p.19-20; IMC Ch22 p.178)
- NOHC/NCHO symbols: held-state is drawn on opposite side (e.g. low-pressure switch). (IMC Ch2, p.16-19)
- Schematic is the troubleshooting tool; wiring diagram is physical. (IMC Ch19, p.167)
- Terminal-strip wiring lets you test field devices from the strip. (IMC Ch26, p.197-200)

### Control transformer / circuits
- Ground control secondary on the coil-common (L2) side so a hot-leg ground fault blows the fuse. (EM Ch2 p.20; Ch3 p.54)
- Dual primary: series (H2-H3) for 480 V, parallel for 240 V. (IMC Ch6, p.76-78)
- Control xfmr fusing: primary <2 A up to 500%; secondary 167% (<9 A). (IMC Ch6, p.80-82)
- Floating secondary gives ghost readings to ground; probe directly across the transformer. (IMC Ch6, p.79-82)
- 2-wire = low-voltage release (auto restart); 3-wire = low-voltage protection (manual restart). (EM Ch2 p.37-38; IMC Ch18)
- Manual starters have no LV release (hazardous for saws, lathes). (IMC Ch3, p.28)
- Never open a CT secondary under load. (EM Ch3, p.57-58)

### Interlocks / sequence
- Reversing: three interlocks (mechanical, pushbutton, NC aux); aux wired NO defeats it. (IMC Ch29 p.213-224; EM Ch8 p.198-200)
- Forward/reverse share one overload relay. (IMC Ch29, p.213)
- JOG double-acting button can latch; use CR seal-in so JOG energizes M only. (IMC Ch30, p.227-229)
- Sequence: series NO aux permissives, timers, current/speed sensing. (IMC Ch31, p.233-236)
- Wye-delta: NC aux interlocks plus 1 s TR2 to avoid contact race. (IMC Ch39, p.305-306)
- Plugging uses a zero-speed switch; derate if >5 plugs/min. (EM Ch8 p.204-205; IMC Ch43 p.346)
- Field-loss (current) relay required for DC shunt motors. (EM Ch5 p.99; IMC Ch33 p.256)

### Relays / coils / suppression
- Coil must work at 85-110% rated voltage; AC inrush 5-20x sealed current; unseated armature burns coil. (EM Ch6 p.140-141; IMC Ch5 p.61-74)
- AC coil ~1 ohm on ohmmeter is normal; ohmmeter finds open coils, not shorted. (EM Ch4 p.82; IMC Ch49 p.426)
- AC coils: MOV/RC across coil; DC coils: reverse-biased flyback diode (installed backward it shorts). (EM Ch9 p.213-215; IMC Ch1 p.7-9)
- Shading coil prevents AC chatter; broken = noisy contactor. (EM Ch6 p.141-142)
- Don't file silver contacts; arcing erosion dominates contact wear. (EM Ch6, p.142-144)
- Derate lamp loads to 20%, inductive to 50% of contact rating. (EM Ch7, p.162-163)
- SSR fails shorted; off-state leakage and heat. (EM Ch7, p.166, 179)
- On-delay vs off-delay timers; electronic off-delay needs continuous power plus trigger; check pin chart. (EM Ch7 p.168-171; IMC Ch7 p.91-93)
- OL contact in control circuit; extra NO contact to PLC input; use interposing relays. (IMC Ch4, p.47-49)
- Unbalance <=1%; heat rise ~2 x (%unbal)^2. (IMC Ch12, p.125)

### Switches
- Pressure differential = cut-out minus cut-in; too little = short cycling. (IMC Ch8 p.96; EM Ch4 p.69)
- All pressure/float/limit/temp switches need snap-action contacts. (IMC Ch8 p.95; Ch51 p.442)
- Mercury float has no differential; use multiple at different heights. (IMC Ch9, p.101-102)
- Flow switch: power to C, NO to coil, NC to no-flow lamp; proves flow only. (IMC Ch10, p.107-111)
- Limit switch NC in series with direction coil stops overtravel. (EM Ch4 p.66-67)
- Pilot devices are not for direct motor switching. (EM Ch4 p.72; IMC Ch3 p.30)
- E-stop NC mushroom, manual reset required. (EM Ch4, p.62-64)

### Sensors
- Inductive prox: ferrous ~2 in, nonferrous ~1 in; hysteresis prevents chatter. (EM Ch4, p.71-72)
- 2-wire prox leakage 1-2 mA can false-trigger PLC inputs. (EM Ch4, p.72)
- Capacitive prox senses nonmetals/liquids, ~1 in. (EM Ch4 p.72-73; IMC Ch16 p.151)
- Photoelectric: through-beam ~300 ft; retroreflective needs polarizing for shiny targets; diffuse ~40 in. (EM Ch4, p.73-74)
- Hall geartooth sensor works down to zero speed; magnetic pickup does not. (EM Ch4, p.76)
- Ultrasonic 4-20 mA span adjustable (4 mA = empty). (EM Ch4, p.76)
- Thermocouple needs cold junction and matched extension wire; RTD Pt100 100 ohm at 0 C. (EM Ch4 p.76-78; IMC Ch14 p.137)
- Thermistor NTC; embedded in stator for motor protection. (EM Ch4 p.78; IMC Ch14 p.138)
- Encoder 1,024 pulses/rev typical; use continuous shielded cable. (EM Ch10, p.243-244)
- Flow: turbine, magnetic (Faraday, needs conductivity), vortex, calorimetric. (EM Ch4 p.79-80; IMC Ch10)
- Ratiometric pressure sensor output scales with supply. (IMC Ch8, p.98)

### Solenoids / valves
- AC solenoid inrush >10x sealed; stuck plunger burns coil; DC cannot. (EM Ch4, p.82)
- Solenoid valve flow arrow; two-way inlet/outlet not reversible. (EM Ch4 p.82-84; IMC Ch13 p.127)

### Troubleshooting / meters
- Voltmeter across an open series component reads source voltage. (IMC Ch49, p.422-428)
- Plunger testers reject ghost voltage but not for 24 V control. (IMC Ch49, p.420)
- Fused jumper across pushbutton to measure coil hands-free. (IMC Ch49, p.427-428)
- Work backward from the last non-operating device. (IMC Ch49, p.428-431)
- Current in all 3 phases: uniform high = load; two high = shorted winding. (IMC Ch49, p.424-426)
- Diode test: one-way continuity good; SCRs fail shorted. (EM Ch9 p.213, 226)
- VFD: wait 5 min, verify bus; bus = 1.414 x Vrms. (EM Ch10, p.240, 254)
- Megger motors only with drive disconnected. (EM Ch9, p.236)

### Logic / debounce
- AND = series NO, OR = parallel NO, NOT = NC; NAND is universal. (EM Ch7 p.176-178; IMC Ch50)
- Contacts bounce 3-4 times; debounce with cross-coupled NAND latch. (IMC Ch51, p.443-445)
- Never leave CMOS inputs floating; wrist strap. (IMC Ch50, p.435)
- Overload must be in series with the latch input or reset auto-restarts. (IMC Ch52, p.448-450)

### PLC
- PLC sees only input number/state; online highlight: lit NC = coil off. (IMC Ch53, p.456-457)
- Use field-wired M aux as seal-in, not internal output contact. (EM Ch10, p.266)
- Wire stop NC, program XIC; broken wire = stop. (EM Ch10, p.266-267)
- Output points ~0.5-3 A; use interposing relay; suppress coils on SSR outputs. (IMC Ch53 p.459-460; EM Ch6 p.141)
- TON resets accumulator when rung false; timers 0.1 s base. (EM Ch10 p.267-268; IMC Ch53 p.461)
- Each rung ends in a coil; no parallel coils. (IMC Ch54, p.468)
- 4-20 mA beats voltage; 250 ohm gives 1-5 V. (IMC Ch55, p.476-477)
- Shielded twisted pair, shield grounded at one end (sensor). (IMC Ch55, p.478-479)
- VFD digital inputs 2/3-wire; no F/R interlock needed. (EM Ch10, p.250-251)

# Power electronics and drives

### Semiconductors and protection
- Diode conducts only forward (+ anode); ohmmeter: one-way continuity good, none = open, both ways = shorted. (EM9.1 p.213; IMC57 p.487)
- Forward drops: Si 0.7 V, Ge 0.4 V, LED ~1.7 V+ (red 1.63-2.03, blue 2.5-3.7). (IMC59 p.494)
- LED resistor R=(Vs-Vf)/I. [BOOK ERROR] IMC example uses 12/0.02 = 600 ohm; correct ~515 ohm with Vf 1.7 V. (IMC59 p.497)
- LED PIV only ~5 V; add series junction diode if reverse voltage possible. (IMC59 p.494)
- Zener: reverse-biased shunt regulator; Vs must exceed Vz; I_z = I_total - I_load. (EM9.1 p.214; IMC58 p.490)
- Three-phase 6-diode bridge: 60 deg pulses, never zero, little filtering needed. (EM9.1 p.214)
- Coil turn-off spikes reach hundreds to thousands of volts; DC coil: reverse-biased flyback diode (installed forward it shorts the coil); AC coil: MOV (~140 V on 120 V coil) or RC. (EM9.1 p.213; IMC1 p.7-8)
- Optocoupler gives galvanic isolation (5 V logic to 240 V AC); PLC inputs/outputs use it. (EM9.1 p.216)
- ESD: wrist strap w/ series resistor, don't touch leads, antistatic packaging; MOSFET/CMOS gates especially vulnerable; never leave CMOS inputs floating. (EM9.4 p.233; IMC50 p.435)
- Megger tests on drive-fed motors: disconnect motor from drive first. (EM9 p.236)

### Transistors / thyristors
- BJT beta = Ic/Ib; poor for direct AC/high V-I; small BJT drives relay (with clamp diode). (EM9.2 p.217-218)
- MOSFET: voltage-controlled, ~no gate current; MOSFET + RC gate = long off-delay timer. (EM9.2 p.220-221)
- Power-MOSFET PWM chopper: Vavg = duty x supply; freewheeling diode across armature. (EM9.2 p.221)
- IGBT = MOSFET gate + BJT output; low loss, fast; preferred in modern drives. (EM9.2 p.222; IMC46 p.368)
- SCR: PNPN, ~1 V drop, latches until anode current < holding current; on DC needs commutation, on AC turns off at zero crossing. (EM9.3 p.224; IMC62 p.508)
- Single SCR on AC = half-wave only; inverse-parallel pair or fully controlled bridge for full control; early firing = higher average output. (EM9.3 p.224-225)
- SCR/triac usually fail SHORTED; check A-K / MT1-MT2 both ways ~infinity. (EM9.3 p.226-228)
- SCR meter test: + anode, - cathode, touch gate to anode -> conducts; may not hold if meter current < holding current. (IMC62 p.511; App.4 p.541)
- Triac = two SCRs back-to-back, common gate; MT2/MT1 tests each half with gate to MT2. (EM9.3 p.226; IMC64 p.517)
- Diac (~15 V breakover, negative resistance) triggers triacs; RC sets firing angle (dimmer). (EM9.3 p.228; IMC63 p.512)
- UJT relaxation oscillator (T=RC) triggers SCR gates; emitter C <= ~10 uF. (IMC61 p.505)
- dv/dt false-triggers SCRs: RC snubber; zero-fired control avoids EMI. (EM6.2 p.149)
- Resistive gate control reaches only 0-90 deg; full range needs phase shift (UJT or diac). (IMC62 p.510; IMC64 p.516)
- GTO can be turned off by negative gate; SCR inverter needs commutation capacitor. (IMC46 p.371)

### SSR / soft starter
- SSR: opto-isolated, triac for AC, MOSFET/transistor for DC; zero-switching for resistive loads; leakage/on-state heat needs derating; fails shorted. (EM7.2 p.163-166)
- Soft starter: ramp ~2-30 s, current limit 200-400% FLA, soft stop 0-120 s, bypass at full voltage; not a VFD. (EM8.2 p.195; EM10.2 p.250)
- Reduced voltage: torque ~ V^2 (50% V -> 25% torque). (IMC36 p.279)

### VFD theory
- Blocks: rectifier -> DC bus (L-C filter) -> IGBT inverter (PWM) -> motor; output always 3-phase. (EM10.1 p.238-241)
- DC bus = Vrms x 1.414: 460 V AC -> ~650-680 V DC; ~325 V DC for 230 V AC (inferred, not in book). (EM10.1 p.240)
- >4 V AC ripple on bus suggests failing bus caps or bridge problem; use bus-voltage test terminal. (EM10.1 p.240)
- Carrier 2-16 kHz: higher = quieter, smoother current, more switching heat. (EM10.1 p.241)
- Keep constant V/Hz (XL=2 pi f L): 460 V/60 Hz = 7.67 V/Hz; 30 Hz -> 230 V. Above base: constant power, falling torque. (EM10.1 p.241-242; IMC46 p.366)
- V/Hz refinements: low-freq boost/IR comp (<~15 Hz), slip comp, stability comp. (EM10.1 p.242)
- Sensorless vector = internal estimates; closed-loop vector = encoder (1,024 ppr typical), full torque at zero speed. (EM10.1 p.242-244)
- Open loop drive does not know actual speed; closed loop corrects with tach/encoder. (EM10.1 p.241)
- Affinity law: half speed = ~1/8 energy on pumps/fans. (EM5.5 p.116)
- SCR-front-end drives create line harmonics; IGBT + diode rectifier gives far fewer. (IMC46 p.368)
- VSI = six-step SCR, torque cogging at low speed; CSI = large, regen, one matched motor; most drives now PWM. (EM10.2 p.252)

### VFD installation, EMI, protection
- IGBT fast edges and long cables -> spikes at motor (up to ~1600 V); use inverter-duty motor, short leads, load reactor. (IMC46 p.370; EM10.2 p.245-247)
- Line reactor: harmonics, spikes, nuisance trips; load reactor: dampen peak V, motor heating/noise, cable length. (EM10.2 p.244-245)
- Shaft voltage causes bearing EDM fluting: ground frame/drive, shaft grounding ring. (EM5.7 p.126)
- EMI: shielded motor cable, EMI filter, >= 8 in separation control vs power, common-mode choke, single continuous shielded encoder cable. (EM10.2 p.246-247)
- Bypass: isolation and bypass contactors interlocked, isolation opens first; DC drives cannot be bypassed. (EM10.2 p.247; EM10.3 p.258)
- Drive overload does not protect feeder cable; external OL for multiple motors on one drive. (EM10.2 p.248)
- Derate drive for high temperature or altitude > 1000 m. (EM10.2 p.252)
- Single-phase input: size drive at ~2x normal three-phase capacity. (EM10.1 p.239)

### VFD parameters, braking, faults
- Program nameplate: freq, FLA, V, hp, magnetizing current (no-load), stator R (phase-phase DC); min/max speed, accel (default 5 s)/decel, carrier freq. (EM10.2 p.251-254)
- Accel 2-120+ s; decel can be sub-second only with dynamic braking. (EM10.2 p.249-250)
- Regen load raises DC bus: dynamic braking (resistor), regen (active front end), or DC injection. (EM10.2 p.249)
- Drive PID: error = setpoint - actual; tune for minimal overshoot. (EM10.2 p.253)
- Before opening drive: LOTO, wait 5 min for bus caps, verify with voltmeter. (EM10.2 p.254)
- Common faults: undervoltage (line), overload, ground short (output wiring/motor), overtemp (reduce carrier/load, ambient < 50 C). (EM10.2 p.255)

### DC drives
- Below base: armature V (constant torque); above base: weaken field (constant hp, falling torque). (EM10.3 p.259; EM5.2 p.98)
- Field-loss detection mandatory: DC motor races on lost field. (EM10.3 p.259; IMC34 p.264)
- Three-phase six-SCR bridge: 230 V AC -> 240 V DC armature/150 V field; 460 V AC -> 500 V DC/300 V field. (EM10.3 p.258)
- Four quadrants via two 6-SCR bridges, one active at a time; regen returns power to line. (EM10.3 p.260-261)
- Voltage feedback = less accurate; tach feedback = speed-regulated; armature current feedback gives current limit. (EM10.3 p.261; IMC34 p.264-267)
- Armature R < 1 ohm: current limit essential (sense resistor, or CTs ~25 hp+). (IMC34 p.264)
- DC injection braking for AC motors: transformer + bridge + series resistor, timer-limited. (EM8.4 p.206; IMC43 p.341)

### Op-amps, 555, microcontrollers
- Inverting gain = Rf/Rin; noninverting = (R1+R2)/R1; no feedback = comparator (single supply: low output not 0 V). (EM9.4 p.230; IMC66 p.527-531)
- 555: thresholds 1/3, 2/3 Vcc so timing independent of supply; astable on-time > off-time; pin 4 reset held high. (IMC65 p.519-522)
- Microcontroller in VFD sets V and f, reads two phase currents and encoder. (EM9.4 p.232)

### Feedback and analog
- 4-20 mA beats voltage output (lead R error: 3 V sensor + 50 ohm -> 17% error); 250 ohm gives 1-5 V. (IMC55 p.476)
- Shielded twisted pair w/ foil ~30,000:1 noise reduction; ground shield one end. (IMC55 p.478)
- Hall geartooth sensor works to zero speed; magnetic pickup amplitude scales with speed. (EM4.3 p.76)

### Formulas
- Ohm: E=IR, P=EI=I^2R=E^2/R. (IMC App p.548)
- hp = T(lb-ft) x rpm/5252 = T(lb-in) x rpm/63,025; 1 hp = 746 W. (EM5.2 p.91; IMC47 p.377)
- Ns = 120 f/P; slip% = (Ns-N)/Ns x 100. (EM5.3 p.102)
- LRA = kVA/hp x hp x 1000/(1.732 E). (IMC36 p.279)



## ITL Grafana / lab config (from Zoe, 2026-11-30)
- ITL HRRs (recorders): 155a = BLUE net (hrr-0000155a); 156a = GREEN net (hrr-0000156a); 1125e = SIM / simulation net (hrr-0001125e).
- Grafana data catalog: LABS-DI (var-prefix=LABS-DI).
- The Grafana DB (var-db) can VARY by dashboard/run. If the default DB selection returns no data, TRY ANOTHER DB option before concluding there is no data.


## Homing diagnostics -- reference case: VP "degenerate home" (STA3/e3, hrr155a, 2026-11-24)
- VP HOMING TIMING RULE (Zoe, authoritative 2026-12-04): the VP homes ONLY on the FIRST energize after a RESET (lab/aircraft power-on or ACT Reset), NOT on every station-enable. READY->LOAD->READY->LOAD uninterrupted -> homes only the first LOAD; no re-home until the next reset. Aircraft behaves the same. Diagnostic implication: 'VP homing' telemetry should appear only at the first LOAD after a reset -- seeing a home again with no intervening reset is abnormal.
- DISARM SWITCH = EPU disabler (Zoe, authoritative 2026-12-04): the pilot **Disarm switch (FTSP-2)**, the red-covered switch on the flight deck, **disables the EPUs / propulsion motors** (controlled shutdown of the props). It does **NOT** disable the VP (variable-pitch) actuators -- do not describe FTSP-2 as a VP disabler. (Corrects a wrong notion that the disarm switch disables the VP.)
Reusable signatures for diagnosing variable-pitch (VP) inverter homing. Telemetry: Databricks
main.hrr.esharedinverterinformationmessage (recorder hrr-0000155a); evpinvertercalibrationdatamessage
may have NO rows for a given period.

GOOD homing (nominal):
- Full state sequence 101 -> 196 -> 197 -> 198 -> 200, no fault.
- ~0.8 s NEGATIVE back-off (~-757 motor-deg; spec -13.33 rad = -764 deg), Iq ~-0.8 to -1.1 A (pushing against gas spring).
- Then ~1.2 s POSITIVE sweep INTO the hard stop; position snaps to the hard-stop reference.
- 196-phase ~2.4 s on REAL stations (e1/e3/e6); total homing ~3.9 s; well inside the 8 s timeout.
- Input-minus-output encoder offset CONSISTENT across stations/runs (~-150 to -550 motor-deg).

BAD homing (DEGENERATE HOME -- silent failure, NO fault raised):
- SHORT homing (196-phase ~1.1 s vs ~2.4 s; total ~2.5 s). COUNTERINTUITIVE: faster homing is SUSPICIOUS, not better.
- Iq WRONG SIGN during back-off (e.g. +0.2 to +0.55 A instead of negative).
- Hard stop declared RIGHT AT the reversal, with little/no positive sweep.
- Result: ~2-3 deg pitch-reference error (input resolver reads ~70 vs expected ~72 deg); input-minus-output
  encoder offset ~1000 motor-deg off vs that station's own good run.
- NO jam, NO comparison failure, NO latches, NO fault state 1051 -- the error is SILENT.

CAUSE:
- Hard-stop detection is purely CURRENT-BASED (Iq above 0.9 A for ~160 ms) with NO travel check
  (Confluence "VP Homing Notes", space INV). If the actuator meets resistance right after reversing,
  detection trips instantly -> "degenerate home": completes without a fault but with a bad reference.
- Abnormal POSITIVE Iq during back-off => MECHANICAL / GAS-SPRING load (gas spring not fully charged,
  mechanical binding), NOT software. Often follows an e-stop recovery from a jam test (the STA3 case did).

HOW TO CHECK next time a homing looks off:
1. Compare 196-phase duration across stations; flag any that is much SHORTER.
2. Check Iq SIGN during the back-off (should be negative).
3. Compute input-minus-output encoder offset; compare to that station's known-good (~-150 to -550).
   Short home + wrong Iq sign + offset ~1000 off = degenerate home, EVEN WITH NO FAULT.
- Emulated stations e2/e4/e5 home in ~0.17 s with NO back-off -- ignore those (not real hardware).

RELATED: Slack #itl_test_data_review "VP STA3 Input and Output Resolver Mismatch" (2026-11-24/25), team concluded
mechanical/gas-spring; Jira IR-1226 "Variable Pitch Not Homing Correctly" (In Verification). Proposed design fix:
require a minimum travel before arming detection and/or raise HardStopDetectionPersistence.

Also: in the two 2026-11-24 captures, the big pitch-travel difference (Set 1 swept to ~50 deg; Set 2 to ~25 then ~5 deg)
was POST-homing COMMANDED motion, NOT a homing difference -- do not confuse commanded pitch with homing behavior.

## Reference: JED00308 S4 Systems Description
Source: JED00308 "Model JAS4-1 Systems Description Document" Rev H, 15 Jul 2025 (FAA project TC17175LA-A),
SharePoint /sites/JBM24/Released Joby EngineeringCertification Documents/JED00308.pdf. Read 2026-11-30 via M365
connector (text only; figure-only content not extractable). Cites are body section/page (PDF page = body page + 31).
Older revs (A, D, E-WIP, F, G) also exist on SharePoint; Rev H is the released copy.

### Vehicle
- JAS4-1 ("S4"): all-electric piloted powered-lift, 1 pilot + 4 pax, MTOW 2,400 kg, VFR only, 7,000 ft max (§2 p.1, Tbl 2-1 p.4).
- Lift regimes: thrust-borne < ~30 kt, semi-thrust-borne 30-80 kt, wing-borne > ~80 kt (§4.3.7 p.36).
- 6 propulsion stations, each = EPU + tilt + 5-blade VP prop (3 m dia) + nacelle (§2 p.1; §7 p.132; §7.2 p.137).
- Station layout: 1 & 4 wing-tip (outboard, pylon tilt), 5 & 6 V-tail tips (pylon tilt), 2 & 3 inboard wing (linkage tilt) (§7.3 p.141).
  Rotation (pilot view, wing-borne): 1,3,5 CCW; 2,4,6 CW (§7.2 p.137). Exact station-number figure is Fig 2-3 (figure only).
- Prop speed up to 1,220 RPM (engine-out), overspeed limit 1,250 RPM (§7.2.1 p.139).
- Effectors: 6 propulsion (torque, RPM, tilt, blade pitch each) + 10 control surfaces: ailerons A1-A4, ruddervators R1-R6 (§4.3.1 p.30; §4.10.4 p.61).

### EPU, inverters (EI/QI)
- EPU motor: compact outrunner synchronous motor, Halbach-array rotor magnets, DUAL windings; rotor bolts straight to prop hub (§7.1 p.134; §7.5 p.145).
  No motor/inverter power, torque or voltage ratings are given in the SDD text.
- EI (Engine Inverter) = 2 QIs (quad inverters) per EPU, 12 QIs per aircraft; EI packaged inside the stator housing (§7.1 p.134; §7.6 p.148).
- Each QI drives 4 motors: propulsion motor, coolant pump/fan motor, VPA motor, tilt actuator motor; SiC MOSFETs; propulsion power board +
  triple inverter board share a DC link (§7.1 p.134; §7.6.1 p.148-149).
- Control modes: propulsion + pump = torque control; VPA + tilt = position control (§7.6 p.148).
- EI reports hard (available power) and soft (cooling-protection) torque limits to the FCC (§7.6 p.148).
- Redundancy: each QI gets HV from a different battery pack and LV/comms via different ESCs; the 2 motor windings/actuators are mechanically
  coupled, so a DC-link short on one QI makes drag torque on the healthy side via body-diode bEMF (§7.1 p.134; §7.6.1 p.148-149).
- Faulty QI is depowered; FCC truth table picks the bad EI half and runs on the healthy half; a non-communicating QI gets its power/network
  removed by ESC command (§7.7 p.149).
- Cooling: oil-based dielectric fluid through EI cold plates, stator windings, radiator; gerotor pump + fan on one dual-wound motor (§7.1 p.136).

### Variable pitch (VPA) and tilt (TASS)
- VPA: synchronous dual-wound motor -> roller screw -> pitch plate -> pitch links -> blade root (§7.2.1 p.137). One VPA per QI side; the two
  actuators' outputs join at the load (§4.10.6.5 p.68).
- Gas spring on pitch plate: prevents blade flattening on loss of pitch control. The -5 deg and +70 deg values are the SOFTWARE hard stops (software-enforced pitch limits), NOT the physical hardware hard stops -- the physical/mechanical hard stops are at -7 deg and +72 deg (just outside the software -5 deg / +70 deg limits) (§7.2.1 p.137).
  (IMPORTANT: VP homing drives into the PHYSICAL hardware hard stop (detected by motor current), NOT the software -5 deg limit -- do not conflate the software hard stops with the mechanical stop; see the "Homing diagnostics -- reference case" section above.)
- Sensors: VP input position = 2 single-wound resolvers (sides A and B); blade position = 1 Hall-effect sensor (Table 7-1 §7.7 p.149).
- FCCs (3, redundant selection) command pitch and set min-safe-pitch low/high control stops per flight condition (§7.2.1 p.138).
- Tilt: dual redundant motors torque-summed via cross shaft; harmonic drive 160:1; input resolver per actuator -> each QI (closed loop);
  output resolver for end-stop determination/fault handling. Inboard/outboard actuators identical except hard-stop position (§7.3 p.141-143).
- Zero Vector Clamp (ZVC): shorts tilt inverter low-side MOSFETs for damped tilt motion on overspeed / loss of control; armed at boot,
  disarmed by the processor once the other tilt in the EPU is confirmed active; works without processor power (§7.6.1 p.148).
- Control surfaces (CSA+CSI, 10x): brushless in-runner motor + 160:1 harmonic drive; input resolver = servo loop, output resolver = monitor/
  end-stop; travel 60 deg TED / 30 deg TEU; CSIs are simplex (one per surface) while EIs are dual-redundant (§4.10.4-4.10.5 p.61-63; §4.3.2 p.31).

### Power (ESDS)
- 4 HV battery packs (2 inboard nacelles, 2 inboard wing roots), 7 modules in series each, ~35 kWh each (140 kWh total) (§8.1 p.150; §8.9 p.188).
- HV bus unregulated 450-706 V (SOC/load dependent) (§11.4 p.207).
- Each pack's DC-Link feeds 3 EPUs; each EPU fed by 2 independent ESDS chains, one per QI; any single battery loss still powers every EPU (§8.6.1 p.175; §8.9 p.188).
- Soft-short (200-600 A) protection is software: FCC commands 0 current from associated inverters, then opens DC-link contactors
  (max break ~680 A); FCC may refuse a contactor-open if it would cause loss of control (§8.8.2.1 p.183; §8.8.4 p.186-187).
- Regen in flight can exceed max charge current at high SOC; sustained excess regen can trip HV-equipment overvoltage cutoff (§8.8.5 p.187-188).

### Network, recorders, and how the lab maps to them
- Two redundant Ethernet backbones, BLUE and GREEN, star topology on 6 ESCs (3 per network; critical pairs Blue1/Green1..Blue3/Green3)
  (§11.2 p.203-206). ESCs make 60 V (JPoDL power+data to Joby equipment) and 28 V (COTS) (§11.2 p.205; §11.5-11.6 p.210).
- Flight-critical nodes duplicate every packet on both networks (UDP, Joby "CMessages") (§11.2 p.205).
- FCC x3, VSC x3, VNC x3, ESC x6, HRR x2, CSI x10, EPU/VPA/tilt actuator x6 each (Table 4-3 p.33).
- HRR (High-Resolution Recorder) x2: one per network, records all traffic via ESC mirror ports; Atom x6425E, 1 TB SSD (~12 h) (§11.3 p.207).
- The SDD says NOTHING about lab/ITL networks. Mapping (from motor_expert.md + Databricks, not the SDD): ITL recorders mirror the aircraft
  scheme - hrr155a = "ITL air blue net", hrr156a = "ITL air green net", hrr1125e = "ITL simulation net" (lab-only, no aircraft equivalent).
- Telemetry naming (inferred from main.hrr + ITL Slack, not the SDD): EAirframePosition e1..e6 = propulsion stations 1-6 (e3 = STA3),
  suffix A/B = the two QIs / sides of that station's EI; main.hrr tables are CMessage types (e.g. esharedinverterinformationmessage).

### Terminology
IFPCS (Integrated Flight & Propulsion Control System), FCC, VSC (Vehicle Sensor Computer), VNC (Vehicle Navigation Computer),
ESC (Ethernet Switch Computer), JPoDL (Joby Power over Data Line), HRR, EPU, EI, QI, EPUI, PESS/EPSS/VPASS/TASS/CSESS (propulsion /
EPU / VP / tilt / control-surface subsystems), CSA/CSI, ZVC, BCDM, BMS, CPPA, HVMDS, PNC (Powered Network Channel), CBIT/PBIT/IBIT/EBIT,
ELC/FLC (element / fault level coverage monitors), FEP (flight envelope protection).


## Tilt: max current (saturation) & HOLD = drive state 227 — diagnostic reference (2026-12-02)

> **CORRECTION (verified against real ITL telemetry 2026-11-24 — see the fault-injection reference case at the end of this file).** This section was first written from Confluence/SIL docs and over-stated 227. Real injections show: **a single-sided input-resolver (excitation) fault isolates only the faulted lane, which drops to 101 (Idle) — NOT 227 — while the healthy lane keeps closed-loop control and carries the load.** 227 on both lanes was observed only when a **C2M comparison latch** (`TiltControlMonitorComparisonFailed`) was the trigger. And a **crew alert DID fire in every observed case** (`Tilt6Degd`; `Tilt3Degd`→`Tilt3Fail` in the 227 case) — the "single-lane 227 raises no CAS" claim below is **contradicted by telemetry**. Read the doc-derived entries below with these corrections in mind.

Reusable playbook for diagnosing a tilt pushing max current and/or entering HOLD.
Sources: Confluence "Tilt Drive State 227 — Entry & Exit on V3 Software" and "Tilt State Machine" (space INV); JED00308 §7.3; telemetry in `main.hrr.esharedinverterinformationmessage`.

**KEY:** "HOLD" = **drive state 227** (Passive / Forced Position Hold). In 227 the motor core turns OFF closed-loop position control and holds the actuator in a magnetic detent by injecting a **fixed, bounded current at a fixed electrical angle**. So a flat, high `Iq` in 227 **is the hold current itself, not saturation** — ALWAYS check `TiltControlCoreState` before interpreting Iq. Both actuator motors drive one output through a **cross shaft** (JED00308 §7.3), so most of these faults appear as the two lanes (A/B) disagreeing.

### What puts a tilt into HOLD (227)
> Note (telemetry-verified): what produced 227 was the **type of latch, not the number of lanes**. A **C2M comparison latch** (`TiltControlMonitorComparisonFailed`) — observed on a **single lane (e3A only)** — sent **both lanes to 227** on enable. By contrast a single-lane **excitation / in-line-monitor latch** isolated only that lane to **101 (Idle)** and the healthy lane kept servoing (no 227). So: C2M latch → both lanes 227; excitation latch → faulted lane 101.
1. **A position sensor is isolated as bad** (persistence-latched comparisons) at: input resolver vs its output/monitor resolver > **6.8°**; the two lanes' control (input) sensors > **72°**; the two lanes' monitor sensors > **2°**. *(An excitation/in-line latch isolates just that lane → 101; a `TiltControlMonitorComparisonFailed` (C2M) latch — even on one lane — drove both lanes to 227 in the data.)*
2. **Unresolved torque fight** (lanes push against each other) — both lanes in state 200 → **immediate HOLD, no exit**.
3. **Electromagnetic lockup** detected by the cross-channel monitor — both in 200 → **immediate HOLD, no exit**.
4. **Lanes lose comms with each other** (comms-valid latch goes invalid).
5. **Companion lane times out** (auto forced hold, enabled by parameter **8040**) or a forced-shutdown command.
6. **Manual entry** via backdoor parameter **8054** (only parameter **8055** undoes THAT path).

**Exit is sticky:** clear the fault FIRST, then command "Reset inverter / sync encoder" (FCC re-admittance reset) or reboot. Resetting with the fault still present latches straight back to 227. **8055 does NOT clear a fault-induced hold.** ~~A single-lane 227 raises NO crew alert (found in SIL/host-sim testing).~~ **CORRECTED:** telemetry shows a CAS alert fired in every observed case — `Tilt3Degd`→`Tilt3Fail` accompanied the real both-lanes 227 event, and single-lane isolations (→101) still raised `Tilt<n>Degd`. Do not assume a silent hold.

### Likely causes of max current (saturation) + how to distinguish
1. **Force fight (A vs B)** — refs disagree from sensor offset / bad sync or homing / cal mismatch → large Iq of **OPPOSITE sign** on A and B while position barely moves; input-encoder refs differ A vs B; often ends in torque-fight HOLD.
2. **Mechanical jam / binding** (linkage, bearing, harmonic drive, FOD) → Iq at limit on **both lanes, SAME sign**; position error growing while input & output velocity ~0; `TiltJamDetected` may set.
3. **Driving into the end stop** (rigging / hard-stop cal offset, or command beyond travel) → saturation always at the **same position near one end**; output resolver stops at the stop while input resolver creeps (drive-train wind-up).
4. **Position sensor fault** (resolver offset, excitation fault, clipping, wrap error) → controller chases a wrong position until it saturates; `TiltControlMonitorComparisonFailed`, excitation/integrity/clipping latches, step between input & output position; leads to **isolation of the faulted lane → 101 (Idle)**, healthy lane keeps control — IF the trip is an excitation/in-line latch. *(A `TiltControlMonitorComparisonFailed` (C2M) latch, even single-lane, drove BOTH lanes to 227 — see corrected note above.)*
5. **Drag from companion lane** (shorted MOSFET / gate-drive fault, other lane in zero-vector-clamp braking state **237**, or shorted turns) → one lane saturates while the other shows abnormal `TiltGateDriveState` / ZVC / `TiltCrossChannelCurrentMonitorLatched` (the electromagnetic-lockup case).
6. **High external load** (aero / thrust moment, gusts, ITL load rig) → saturation tracks airspeed, prop thrust, tilt angle; position still follows (slowly); both lanes SAME sign.
7. **Motor / commutation fault** (open or lost phase, phase-to-ground, wrong e-angle alignment after a sync) → high current, little motion; phase-current sum imbalance, phase over-current, unequal phase currents.
8. **Low DC-link / back-EMF voltage limit** → Iq can't reach setpoint at higher speed; DC-link low; below min-performance voltage goes to Active Damped.
9. **Thermal derating / cold stiff lubricant** → saturation sets in earlier with stator/ambient temp; friction higher when cold.
10. **Command / tuning transients** (step commands, position re-reference jump after a reset or sync-encoder command, wrong current limit in the per-station parameter file) → short saturation spikes aligned to command steps/resets/param flashes; clears once command settles.

### Telemetry (all in `main.hrr.esharedinverterinformationmessage`, by station e1–e6, lane A/B)
- `TiltControlCoreState`: 200 running, **227 hold**, 237 Active Damped (ZVC).
- `TiltIqActual` vs `TiltTorqueSetPoint`: at the limit? do A and B agree in sign?
- `TiltPositionSetPointInRadians` vs `TiltCalibratedOutputEncoderInRadians` / `TiltCalibratedMonitorPositionSensorInRadians` vs the wrapped/unwrapped input encoder: tracking error, input-vs-output mismatch, A-vs-B difference.
- Latches: `TiltJamDetected`, `TiltControlMonitorComparisonFailed`, `TiltMonitorSensor{Excitation,Integrity,Clipping}LatchFailed`, control-sensor in-line monitor latches, `TiltCrossChannelCurrentMonitorLatched`, `TiltGateDriveState`.
- Comms: `PeerToPeerCommunicationValid` / `PeerToPeerCommunicationPersistenceCount`.
- Context: DC-link voltage, stator temps, airspeed, prop thrust, FCC commands around the event.

### Triage order
1. Check the state. If **227**, a flat Iq is the hold current → find the latch that triggered it.
2. If **200**, check the **sign of Iq on A vs B**: opposite = force fight; same sign + no motion = jam or end stop; same sign + motion = external load.
3. Then check sensor agreement, then electrical health.

## Reference case: single-sided input-resolver fault injection, ITL hrr155a, 2026-11-24 (tilt e6, VP e3, aileron 2)
Sources: `main.hrr.esharedinverterinformationmessage`, `eaileronfeedbackmessage`, `eaileronupdatecommandmessage`, `eruddervatorfeedbackmessage`, `ecsifpgadiscreteismstatusregistermessage`, `emissiondisplayactivecrewalertsmessage`. Lab-local PST = UTC−8; the CSA window (16:43–16:51 PST) is on date 2026-11-25 UTC. No injection-command log on the real stations → injected channel identified from whichever lane deviated (so persistence from the injection instant can't be measured).
- **GOOD / nominal:** both QI lanes in 200 with the same Iq (load shared ~50/50 — tilt ~0.07 A each, VP ~−0.68 A each); in-line latches 0; CSA eActive, control/monitor delta < 0.5°, `ActuatorControlPositionSensorRemoteBit` = true. Baseline quirk: ruddervator e1 carries a 1.0–1.85° control/monitor offset all day (not a fault).
- **BAD, TILT (e6A, 19:13:01.85 UTC):** `TiltControlSensorExcitationInLineMonitorLatched` → e6A **200→101 (Idle)** (Iq 0, `TiltInputEncoderStatus` 128) within ~50 ms; **e6B stays in 200 and servoes alone** (slews 14°→90° at 19:15, Iq up to 0.52 A). CAS `Tilt6Degd` at 19:13:02.49. **NOT 227.** `TiltControlMonitorComparisonFailed` never set.
- **BAD, VP (e3A, 23:14:45.9 UTC):** `VariablePitchControlSensorExcitationInLineMonitorLatched` → e3A **200→101**, status 128; **e3B stays in 200**, Iq steps −0.53 → −1.38 A (takes the full load), pitch keeps tracking commands 6.5–16.9°. `VariablePitchControlMonitorComparisonFailed` latches later (23:15:12), only after the idle lane's input drifts (consequence, not trigger). CAS `Vp3Degd` at 23:14:47.29.
- **BAD, CSA (aileron 2 = e2, CSI node 25, 00:46:41.671 UTC):** `EOperationalState` eActive→eIdle, then the control-sensor remote BIT goes false 40 ms later; surface freezes at ~0.27°; FCC holds A2's command at 0.101° while A1/A3/A4 keep moving (A2 dropped from allocation). CAS `Aileron2Fail` at 00:46:42.30. **Recovered by FCC `IsmReadmittanceReset` at 00:48:24.075 → eActive at 00:48:24.091** (not permanently latched). CSI FPGA ISM channel health stayed 1 (healthy) on all nodes. The control/monitor delta stayed ~0.03°, so the 4° delta check did NOT catch it. No ruddervator was injected (so no aileron-vs-ruddervator contrast in this data).
- **Contrast — the 227 path (e3 tilt, 18:42–18:45 UTC):** a single-lane `TiltControlMonitorComparisonFailed` latched on e3A while the drive was idle (18:42:06); on enable at 18:44:42 **BOTH lanes went 101→227** at ~0.62 A fixed; `Tilt3Degd` at 18:44:43, then `Tilt3Fail`; cleared on power cycle. (Separately, 19:03:59 both e3 lanes went 200→227 at ~8.5 A with no ISM bits — the tilt control-sensor hardover injection; see the hardover entry in the fault library below.)
- **ROOT CAUSE / takeaway:** an excitation (in-line) fault isolates only that lane (→101), and the healthy lane keeps closed-loop control, for both tilt and VP. A latched **C2M** on tilt (both lanes) is what produced 227. **Every case raised a CAS alert.** `PeerToPeerCommunicationValid` reads false everywhere on the ITL (not usable). Couldn't confirm the 6.8° / 13.5° angle thresholds — both lane-drops were triggered by the excitation latch, not the angle comparison.



## Baseline: NOMINAL ITL flight 0 -> 160 kt -> 0 (hrr155a, 2026-11-20) -- diff future datasets against this
**Window pointer:** _date 2026-11-20, UTC 21:00:24-21:14:00 (PST 13:00:24-13:14:00). hrr-0000155a = ITL air blue net;
hrr-0000156a (green) is a mirror. Build: unknown (eversionnumbermessage has no rows in the window; _hrr_name is blank).
Tables: esharedinverterinformationmessage (tilt/VP/motor by EAirframePosition e1A..e6B), ecalibratedairdatamessage (airspeed =
sqrt(2*DynamicPressure/1.225)*1.94384 kt; 3 nodes), eaircraftmodestatemessage, eaileronfeedbackmessage / eruddervatorfeedbackmessage
(EAirframePosition e1..e4 / e1..e6 = A1..A4 / R1..R6; CSI nodes 24-27 / 28-33), emissiondisplayactivecrewalertsmessage (CrewAlertIdsString).
**Clean nominal span = 21:03:51-21:11:39** (eFly up to the e3 VP event below). Analysis used 10 s buckets.

**Timeline (UTC):**
- eReady -> ePreLoad 21:00:31 -> eLoad 21:01:00.
- Tilt/VP enabled 21:01:00-21:01:10, with VP homing 196/197/198 -> 200.
- CSA BIT sweep at 21:02:10-21:02:20 (all 10 surfaces -30 -> +60 deg) during eIbit (21:02:09-21:03:08).
- Motors spin up at 21:02:30 (A lanes 211-213, B lanes 220-224 -> 200).
- ePreFly 21:03:33 -> eFly 21:03:51-21:11:53.

| Phase (UTC) | Airspeed | Tilt | VP pitch |
|---|---|---|---|
| Hover 21:04:00-21:05:30 | ~0 kt | 90.4-90.8 deg | 3.4-9.3 deg |
| Conversion 21:05:30-21:06:30 | 0 -> 113 kt | 90 -> 0 deg, done by ~21:06:30 | -> ~45 deg |
| Cruise accel 21:06:30-21:07:40 | 113 -> 160.0 kt (peak 21:07:40, max 160.2) | e1/e2/e4/e5 0.0-0.1, e3 -0.5, e6 -0.4 deg | 44 -> 60 deg, max 65-69 |
| Decel 21:07:50-21:08:30 | 160 -> 90 kt | ~0 deg | -- |
| Reconversion 21:08:20-21:09:40 | 90 -> 0 kt | -> 88-90 deg (78 deg at 21:09:00) | -> ~5 deg |
| Hover/land 21:09:40-21:11:39 | 0 kt | 80-90.7 deg | -5.3 to 23.6 deg (e5/e6 touch ~-5 deg = gas-spring low stop) |

- Static pressure drops ~2,100 Pa at 160 kt (~+580 ft) and ends ~450 Pa above the start, so this is the sim ending at a different elevation, not a fault.
- Disarm is ~21:11:50 (motors 101/102). ePreReady 21:12:18; tilt/VP/CSA go to 101/eIdle at 21:12:10-21:12:20.

**NOMINAL signatures, eFly 21:03:51-21:11:39, all 6 stations:**
- **States:** Tilt and VP on all 12 lanes = 200 only. No 101/227/1003/1051, and no tilt or VP C2M, in-line, monitor-latch or magnet-array bits.
  - TiltJamDetected, the CrossChannelCurrent latches and Hall blade angles are NULL in this build. PeerToPeerCommunicationValid is not usable.
  - All 10 CSAs stay eActive 21:01:00-21:12:18, with control and monitor remote BIT = true, no ActuatorVelocityMonitorTripped and no ShutdownRequest.
- **Load sharing:** A/B mean |Iq| ratio is 1.00 (0.98-1.01) for both tilt and VP, at every station and in every phase. Both lanes track each other.
  A ratio departing from 1.0, or one lane at ~0 A while the other carries load, is the single-lane-fault signature (see the fault-injection case).
- **Tilt Iq:**
  - Hover/cruise hold: |Iq| 0.01-0.3 A.
  - Conversion/reconversion slews: real stations e1/e3/e6 peak about -1.4 to +1.3 A. e2/e4/e5 peak -4.7 to +3.5 A, mean |Iq| 0.6-1.4 A.
  - Hover-2 gusts reach ±2.5 A on e4/e5.
- **VP Iq:**
  - Real stations e1/e3/e6: -1.1 to +0.6 A, mean |Iq| 0.19-0.52 A.
  - e2/e4/e5: -2.1 to +2.0 A, with a narrow -0.48 to -0.36 A band in hover-1.
  - MotorTorqueSetPoint reads 0 throughout, so it is not usable here.
  - e2/e4/e5 have distinctly different (plant-model) Iq. This is consistent with the emulated-station set seen on 11-24; that is inferred, not labelled in the data.
- **CSA positions:**
  - Low-speed high-lift: all 10 surfaces go symmetric to +60 deg TED at 21:05:35-21:05:55 (start of conversion, < ~50 kt) and again at 21:09:15-21:09:45 (< ~40 kt). They return to 0 in hover and retract by ~21:06:05.
  - Cruise pitch trim: ruddervators -6 to -13 deg (TEU), ailerons ~0 deg.
  - Maneuvers:
    - Antisymmetric aileron roll inputs (A1/A2 vs A3/A4) at 21:07:00 (~±10 deg), 21:07:20 (~±4 deg) and 21:08:05-21:08:15 (~±12 deg, largest).
    - Symmetric ruddervator pitch excursions at 21:06:15-21:06:30 (to -13 deg) and 21:07:50-21:08:10.
    - Ruddervator differential (R4-R6 ~1.6 deg above R1-R3) at 21:08:50-21:09:05, during reconversion yaw.
    - A pre-takeoff ruddervator check of ~8 deg at 21:03:50.
  - Full-window extremes: -23 to +60 deg.
- **CSA control-minus-monitor |delta| (p50 / p99 / max, deg):**
  - Typical: A1, A3, R2, R5 0.00/0.002/0.01. A4 0.01/0.14/0.24. R3, R4, R6 0.02/0.10-0.17/0.21.
  - **A2 0.09/0.38/0.47.** **R1 0.05/1.03/1.99 = the known ruddervator e1 baseline offset.**
  - Anything > 0.5 deg (except R1 < 2 deg) is off-baseline. The CSI trip is 4 deg.
- **CAS in eFly:** none for tilt, VP or CSA.
  - Benign or lab-artifact alerts present: always-on AileronHot, RudrvatorHot, AvionicsFault, BattPumpFail, CabinCondFail/Fault, DefogFail, Switch1Degd.
  - Doors Unlocked 21:03:50-21:11:55. Batt2/Batt4EstInvalid 21:05:45-21:11:55.
  - **Epu4Hot and Epu5Hot 21:07:35-21:08:05** at peak speed, on emulated stations: expected in this profile.

**Excluded from the bands above — INTENTIONAL operator action, not a fault (post-landing, 0 kt, still eFly):**
- e3 VP, both lanes 200 -> **1003** at 21:11:39.86. VP Iq dropped to 0 with no ISM/C2M bits set.
- With no drive torque, pitch ran from 5.4 deg to 23 deg within 0.5 s and up to ~76-77 deg on the output encoder. This is the gas spring driving toward the high stop.
- CAS Vp3Degd, then **Vp3Fail 21:11:40-21:13:10**. Cleared by an e3 power cycle at 21:13:22-21:13:25 (91/95 -> 101, motor 1008).
- During the reboot, Epu3/Tilt3/Vp3 Degd/Fail flickered and boot-time latches set (tilt input status 194, VP 130). That is the normal reboot artifact.
- **Cause of the 1003: INTENTIONAL operator action — operator-commanded, NOT a fault** (confirmed by Zoe, 2026-12-02). State 1003 here is an operator-induced VP state, not an anomaly; do not treat it as a failure signature when diffing future datasets. The downstream Vp3Degd/Vp3Fail and the gas-spring pitch runaway are the expected consequences of that commanded state with drive torque removed.


# Motor fault signature library (per-fault expected results)
Built from Zoe's fault-injection training spreadsheet (`Claude Motor Fault Injection Training(Grafana Data).csv`), 2026-12-02/03. One entry per injected fault = the EXPECTED reference result, to diff future datasets against. Compare also to the **nominal baseline** (above). All times UTC (lab PST + 8 h); injected channel inferred from the deviating lane (no injection log on real stations). **Recorders:** ITL = hrr-0000155a (blue) / 156a (green), data **through 2026-11-25 19:55:20 UTC only**; later dates (e.g. VP hardover 12/01) need another recorder — hrr306/307 = "SCITL2", a different lab, not the ITL.

## Drive / operational-state glossary (observed on this build)
- **200** = running/servoing (nominal). **101 / 102** = idle/disarmed (normal post-run). **eActive / eIdle** = CSA running / disabled.
- **227** = tilt forced position hold, BOTH lanes. Reached by a JAM or a CONTROL-SENSOR HARDOVER (both lanes, no bits) or by a C2M comparison latch. Hold current ≈ **8.51 A armed / ~0.5 A disarmed — NOT a discriminator**.
- **1003** = propulsion/VP offloaded to zero torque (also the 11-20 INTENTIONAL operator VP action; telemetry cannot distinguish commanded vs caused).
- **1004** = QI shut down (seen after battery loss). **1007** = a drive's fault state — appears for INTERPHASE SHORT, DUAL-CHANNEL LOSS and TRIPLE-INVERTER board (NOT short-specific). **1008** = VP short fault state.
- **1090** = QI lost its HV DC bus. **1092** = QI rebooted mid-session (post-power-cycle). **1051** = VP homing fault.

## How to classify a fault (decision order)
1. **Count how many drives / QIs / stations change at once**, check the **DC bus**, and whether **messages keep flowing** → system-level vs single-channel.
2. **System-level:** all 4 drives on one QI + **bus collapse** = HV loss (→1090); all 4 + **silence** (no msgs) = PoDL loss (reboots to 1092 on return); **3 drives** on one QI = triple-inverter board (→1007); **both lanes of one actuator** = dual-channel loss (→1007); **one QI on each of 3 stations at once** = battery loss (1003→1004 + 3 control surfaces).
3. **Single-channel actuator faults:** see the family entries below (input vs monitor sensor, short, jam, hardover).
- Common to ALL system faults: no sensor latches set, every one needs a power cycle, and any loss of a station's thrust triggers the fleet rpm rise.

## Families (entries below, except input-resolver which is the reference case above)
- **Input / control-sensor (single-sided) resolver:** see [[fault-injection reference case]] above — tilt/VP faulted lane → **101**, healthy lane carries the load, Tilt#/Vp#Degd; CSA → eIdle with the **control** BIT false.
- **Monitor / output-resolver (single-sided), Interphase short, Actuator jam, Control-sensor hardover, Power/system:** below.
- **Motor phase-open (tilt / VP / CSA):** **AWAITING DATA from Zoe** (no injection window in the spreadsheet yet — TODO).


## Fault library: single-sided MONITOR sensor / OUTPUT resolver (ITL hrr155a; tilt e6B, VP e6A, ruddervator R3)
Sources: main.hrr.esharedinverterinformationmessage, eruddervatorfeedbackmessage, eruddervatorupdatecommandmessage,
emissiondisplayactivecrewalertsmessage. Times are UTC (PST + 8 h). There is no injection log for real stations, so the injected
channel is the lane that deviates. Compare with the CONTROL/input-resolver case ([[fault-injection reference case]], MEMORY.md ~l.553)
and the nominal baseline (~l.564).

**One-line rule:** a monitor/output-resolver fault does NOT take a QI lane out of 200.
- Tilt and VP keep servoing on BOTH lanes, with identical Iq (A/B ratio 1.00, same as nominal). Only monitor-side bits and an Epu#Fault CAS appear.
- Contrast: a control/input fault drops the faulted lane to 101 (Iq 0) and the healthy lane carries the full load (Tilt#/Vp#Degd).
- The simplex CSA has no second sensor to fall back on: it goes eIdle and freezes, exactly as for a control-sensor fault. The two are told apart by WHICH remote BIT drops.

### A) TILT monitor/output resolver: e6B. Window 2026-11-25 18:20:00-18:24:56
- **Onset 18:23:11.845.** TiltOutputEncoderStatus 0 -> 130. TiltMonitorSensorExcitationLatchFailed at .846, then TiltMonitorSensorIntegrityLatchFailed at .852.
- **Output reading:** e6B's output angle steps +1.5 deg (53.7 -> 55.25 vs e6A 53.65). It then reads +1.3 to +5.3 deg above e6A for the rest of the run (e.g. 94.4 vs 90.0 deg at 18:25:00).
- **Not set:** TiltControlMonitorComparisonFailed, the control in-line latches, any e6A bit. The offset stayed under the 6.8 deg C2M threshold.
- **States:** e6A and e6B **stay 200**. Iq is identical on both lanes (0.43-0.45 A while slewing 54 -> 90 deg); tilt control is unaffected.
- **CAS:** **Epu6Fault** from 18:23:12.798 to the end of the run. NO Tilt6Degd. MaintEpu at 18:24:53.
- **Recovery:** the latches stay set until the end-of-test disarm at 18:25:05-06 (all stations -> 101). Not cleared within the window.

### B) VP monitor/output resolver (Hall): e6A. Window 2026-11-24 23:23-23:32
- **Precondition:** the prop must be spinning. VariablePitchCalibratedOutputEncoderInRadians reads -100 (status 0x80000000) until spin-up at ~23:25:15.
- **Onset 23:27:50.352.** VariablePitchOutputEncoderStatus 0 -> 1. MonitorSensorOutputSignalRangeLatchFailed at .366, then MagnetArrayIntegrityLatchFailed at .591.
- **Output reading:** e6A's output then reads garbage (-37 to -39 deg at 23:28:15-35, ~105 deg at 23:28:55-23:29:05) while e6B reads ~54 deg.
- **C2M:** VariablePitchControlMonitorComparisonFailed set at **23:28:11.243**, about 21 s after onset, once the bad monitor reading exceeded the 13.5 deg C2M threshold.
- **States:** e6A and e6B **stay 200** the whole time. Iq is identical on both lanes (-0.22 to -0.41 A) and the input encoder readings agree. Pitch control is unaffected.
- **CAS:** **Epu6Fault** from 23:27:51.289 to 23:29:28.501. NO Vp6Degd.
- **Recovery: NOT sticky here.** At **23:29:26.865** all three bits cleared together (status 1 -> 0), with no state change or power cycle.
  The data can't tell whether that was the injection being removed or a reset command. Contrast: the input-fault case latched until a power cycle.
  The excitation monitor latch did not set.

### C) CSA monitor/output resolver: ruddervator R3 (EAirframePosition e3, CSI node 30). Window 2026-11-25 00:21-00:29 (= 2026-11-24 16:21-16:29 PST)
- **Onset 00:24:36.776.** The monitor reading steps -9.59 -> -34.98 deg while the control sensor stays at -9.59: delta 25.4 deg (the CSI trip is 4 deg).
- **10 ms later (.786):** EOperationalState eActive -> **eIdle**.
- **At .836:** **ActuatorMonitorPositionSensorRemoteBit -> false.** The control-sensor BIT stays true. No VelocityMonitor trip and no ShutdownRequest.
- **FCC response:** R3 is frozen at -9.58 deg, and the FCC holds R3's command at -9.65 deg while R1/R2/R4-R6 keep moving (-8 to -17 deg). R3 is dropped from the allocation.
- **CAS:** **Rudrvator3Fail** from 00:24:37.291 to 00:26:41.524.
- **Recovery:** the monitor reading returns at 00:26:23.236, but R3 **stays eIdle with the BIT false (latched)**.
  The FCC sends IsmReadmittanceReset at **00:26:40.231**; R3 goes eActive at .248 and the BIT is true at .338. R3 then tracks the other ruddervators.
- **vs the A2 control-sensor case:** same eIdle, freeze, re-admittance path and *#Fail CAS. Difference: the **monitor** BIT drops (not the control BIT), and the control-vs-monitor delta is large (25 deg vs 0.03 deg).
  Aileron vs ruddervator: no difference in the CSI behaviour. Only the CAS name differs (Aileron#Fail / Rudrvator#Fail).

### Distinguishing table (diff a new dataset against this)
| | Nominal | Control/input fault | Monitor/output fault |
|---|---|---|---|
| Tilt/VP state | 200 both lanes | faulted lane 101, Iq 0 | **both stay 200** |
| Iq A/B | ratio 1.00 | healthy lane ~2x / carries all | **ratio 1.00** |
| Tilt bits | none | ControlSensorExcitation (in-line) | **MonitorSensorExcitation + Integrity**, OutputEncoderStatus 130 |
| VP bits | none | ControlSensorExcitation, C2M later | **MonitorSensorOutputSignalRange + MagnetArrayIntegrity**, OutputEncoderStatus 1, C2M after ~21 s |
| CAS | lab artifacts only | Tilt#Degd / Vp#Degd | **Epu#Fault** (no Tilt/Vp Degd) |
| CSA | eActive, delta < 0.5 deg (R1 < 2 deg) | eIdle, control BIT false, delta ~0 | eIdle, **monitor BIT false, delta large** |
| CSA CAS / recovery | none | Aileron#Fail; IsmReadmittanceReset | Rudrvator#Fail; IsmReadmittanceReset |


## Fault library: INTERPHASE SHORT (two phases shorted) -- tilt e6A, VP e6A, aileron A2, propulsion e6A (ITL hrr155a)
Sources: main.hrr.esharedinverterinformationmessage (tilt/VP), **main.hrr.equadinvertertelemetrymessage** (propulsion; about 10 Hz per lane:
PropulsionDriveState, PropulsionPhaseCurrent, MotorTorque, PropulsionMotorSpeedInRpm, TiltDriveState/VariablePitchDriveState, DcBusVoltage),
eaileronfeedbackmessage, eaileronupdatecommandmessage, emissiondisplayactivecrewalertsmessage. Times are UTC.
**What is NOT observable on hrr155a:**
- `*CrossChannelCurrentMonitorLatched`, `*JamDetected` and `TiltGateDriveState` are NULL.
- The per-phase current and gate/ZVC tables (einverterphasevoltagesandcurrentsmessage; einvertermotortelemetrymessage with GateDriveState,
  IsZvcActive, PhaseVoltageErroneousPersistenceCounterA/B/C) exist only on other benches (e.g. hrr-0000293a/329a), not on the ITL recorders.
- So the "current signature" below is lane Iq / propulsion phase-current magnitude, not a per-phase imbalance.
- No 237 (ZVC / Active Damped) and no 227 was seen in any short.

**One-line rule:** an interphase short takes the faulted lane to a NEW fault drive state, **1007 (tilt, propulsion) or 1008 (VP)**.
- **CORRECTION (power/system batch):** 1007 is a generic per-drive inverter-fault state. It also appears for dual tilt channel loss (both lanes, ~4 s apart) and triple-inverter failure (VP -> tilt -> pump on one QI).
  A short is identified by **one drive on one lane** going 1007 while the partner carries on, with no bus change and nothing else on that QI.
- The faulted lane's Iq is ~0 within 100 ms. **No ISM/sensor bit sets** (no C2M, in-line or monitor latch).
- The healthy lane stays 200 and carries the load. Its |Iq| / phase current steps up (≈2x for the actuators, ≈1.15-1.35x plus a transient for propulsion).
- The fault state is **sticky until a power cycle** (91/95 -> 101, motor 1008). CAS = **Tilt#Degd / Vp#Degd / Propulsion#Degd**. CSA: eIdle with **both BITs still true**.

### A) TILT interphase short: e6A. Window 2026-11-24 19:50:18-19:56:27
- **19:53:52.682:** e6A TiltControlCoreState 200 -> **1007** (TiltDriveState 1007 in the quad telemetry too). e6A Iq -0.43 -> 0.00 A within 100 ms.
- **Healthy lane:** e6B stays 200. Immediate Iq transient -1.42 A (bucket range -2.2/+4.5 A).
  It then slews the tilt alone 0 -> 90 deg (19:54:30-19:55:30) with mean |Iq| 0.4-1.45 A and peaks ±3.4 A. Nominal is ~0.1-0.2 A per lane with a 1.00 ratio.
  The heavier healthy-lane current includes dragging the shorted winding.
- **Bits:** none. No C2M, in-line or monitor latches (sensor-agnostic fault).
- **CAS:** **Tilt6Degd** from 19:53:54.170.
- **Recovery:** 1007 persists through disarm (19:55:50) until the **power cycle at ~19:57:50**. During the reboot, Epu6/Tilt6/Vp6/Propulsion6 Fail flicker (the normal reboot artifact).
- An identical earlier attempt at 19:46:26.867 (e6A -> 1007, power cycle ~19:49:20) sits just before the stated window.

### B) VP interphase short: e6A. **WINDOW MISLABELED -- actual 2026-11-25 17:15:45-17:20:48 UTC** (spreadsheet says 11-24)
- hrr155a/156a have no data on 11-24 before 17:31:55, so the stated 11-24 window is empty. The same clock time on 11-25 matches the injection.
- **17:18:29.073:** e6A VariablePitchControlCoreState 200 -> **1008**. Iq -0.13 -> 0.01 A within 100 ms.
- **Healthy lane:** e6B stays 200 and its mean |Iq| ~doubles (0.32 -> 0.6-1.1 A, peaks -2.6/-3.95 A). Pitch keeps tracking (21.7 -> 13-18 -> 2 -> 14 deg).
- **Bits:** none.
- **CAS:** **Vp6Degd** from 17:18:29.313.
- **Recovery:** 1008 persists through disarm (17:20:40) until the power cycle at 17:21:50.
- A second e6A VP 200 -> 1008 event exists at **2026-11-24 22:42:17.896** (to ~22:46:13). It is probably another VP-short run and is not characterized here.

### C) CSA interphase short: aileron A2 (EAirframePosition e2, CSI node 25). Window 2026-11-25 00:33-00:39 (= 11-24 16:33-16:39 PST)
- **00:36:46.030:** EOperationalState eActive -> **eIdle**, with **control AND monitor remote BITs both still true**. DC bus 649 V is normal. No VelocityMonitor trip and no ShutdownRequest.
- **FCC response:** the surface freezes at -0.54 deg. The FCC holds A2's command at -0.53 deg while A1/A3/A4 keep flying the roll inputs (±3-4 deg) and the 60 deg high-lift sweep.
- **CAS:** **Aileron2Fail** from 00:36:47.291.
- **Recovery:** NO IsmReadmittanceReset was sent and A2 stays eIdle through disarm (00:39:15). Aileron2Fail persists across the CSI reboot (~00:40:25, then MaintFcs) until 00:41:21.

### D) EPU / PROPULSION interphase short: e6A. Window 2026-11-24 19:32:49-19:38:59
- **19:35:21.263:** e6A PropulsionDriveState 200 -> **1007**. PropulsionPhaseCurrent 126 A -> 0.1 A and MotorTorque 351 -> 0 within ~0.3 s.
- **Healthy lane:** e6B stays 200. Phase current 125 -> **168 A (peak 253 A)**, then settles at 140-148 A. Torque 350 -> 475-485 N·m, then ~400-420 N·m.
  Station torque falls from ~700 to ~415 N·m, but **RPM is held** (270-274 vs e1 275 rpm).
  Later e6B alone carries up to 174 A / 502 N·m at 1,224 rpm, vs ~110-120 A on single lanes of healthy stations.
- **Unaffected:** tilt and VP on e6 stay 200.
- **Bits:** none.
- **CAS:** **Propulsion6Degd** from 19:35:22.156.
- **Recovery:** 1007 persists through disarm (19:38:00) until the **power cycle at ~19:39:30** (then the reboot-artifact Epu6/Tilt6/Vp6 Fail flicker).

### Distinguishing table (diff a new dataset against this)
| | Nominal | Control/input fault | Monitor/output fault | **Interphase short** |
|---|---|---|---|---|
| Faulted lane state | 200 | **101** | 200 (stays) | **1007 tilt/prop, 1008 VP** |
| Faulted lane Iq | shared | 0 | shared (ratio 1.00) | **0 within 100 ms** |
| Healthy lane | ratio 1.00 | carries all (~2x) | ratio 1.00 | carries all (actuators ~2x+, prop ~1.2-1.35x, 253 A transient) |
| Sensor/ISM bits | none | ControlSensorExcitation (+C2M later on VP) | Monitor latches + OutputEncoderStatus | **none** |
| CAS | lab artifacts | Tilt#/Vp#Degd | Epu#Fault | **Tilt#/Vp#/Propulsion#Degd** |
| Recovery | -- | power cycle | self-clear (VP) / disarm (tilt) | **power cycle (sticky)** |
| CSA | eActive | eIdle, control BIT false | eIdle, monitor BIT false, large delta | **eIdle, BOTH BITs true, delta ~0; Aileron#Fail; no re-admittance** |
- Tell a short apart from a control-sensor fault (both Degd, both lane-out): the **state number (1007/1008 vs 101)** and the **absence of any sensor latch**.


## Fault library: ACTUATOR JAM -- tilt e3 (+ e6 repeat), aileron A2 (ITL hrr155a); VP e1 (SCITL2 hrr306a)
Sources: main.hrr.esharedinverterinformationmessage (tilt/VP), equadinvertertelemetrymessage (motor state), eaileronfeedbackmessage,
eaileronupdatecommandmessage, eruddervatorfeedbackmessage, emissiondisplayactivecrewalertsmessage. Times are UTC.
CSA positions are raw radians in the HRR (high-lift 1.047 = 60 deg) and are converted to deg below.
**Not observable:** `TiltJamDetected` / `VariablePitchJamDetected` are **NULL** for the whole build (never populated). So a jam is identified
by its signature, not by a flag. Tilt/VP Iq is lane Iq. The CSA feedback message has no current field.

**One-line rule (CORRECTED after the hardover batch):** a tilt jam -> both lanes 227 with **no lead-in**: 227 within 1-3 ms of the torque command saturating, no A/B input disagreement, ~0 motion.
- The 227 end state (both lanes, +8.51 A same sign, no bits, Tilt#Fail) is **shared with the control-sensor hardover**. See that entry for how to tell them apart.
- **Tilt** -> both lanes 200 -> **227** at the same ms. Each lane then holds a fixed **+8.51 A, same sign** (= TiltTorqueSetPoint, the 227 hold level while propulsion is armed), with ~0 motion and **no sensor/C2M bits**.
  CAS **Tilt#Fail** (not Degd). Power cycle to recover.
- **CSA** -> the surface freezes while the FCC command winds away from it. Then the **FCC drops Enable and the CSI goes eIdle with both BITs true**. CAS Aileron#Fail.

### A) TILT jam: e3. Window 2026-11-24 21:23-21:27 (valid)
- **Pre-event:** e3 tilt stationary at 85.5 deg, both lanes 200, |Iq| ~0.
- **21:25:42.252 (e3A) / .254 (e3B):** both lanes 200 -> **227** simultaneously. There was no ramp or slew beforehand.
- **Current:** each lane then holds a **constant +8.51 A, same sign on A and B** (A/B ratio 1.00). TiltTorqueSetPoint = 8.51.
  That is ~30-60x nominal hold (0.01-0.3 A) and ~6x a nominal slew peak (~1.4 A).
- **Motion:** output moves only 0.02 deg (input encoder ~0.15 rad). No pre-trip motion. (The 8.51 A is the 227 hold level, not evidence of a stall: the hardover shows the same value.)
- **Bits:** none. No C2M, in-line, monitor or OutputEncoderStatus bits. JamDetected is NULL.
- **Disarm** (motors 101 at ~21:26:10-20): the hold current falls to **~0.46 A** but the state **stays 227**.
- **CAS:** **Tilt3Fail 21:25:43.261 -> 21:28:06.286** (1.0 s after 227). No Tilt3Degd before the reboot.
- **Recovery:** e3 power cycle at 21:28:21-25 (91/95 -> 101). Reboot-artifact Epu3/Tilt3/Vp3/Propulsion3 Degd/Fail flicker 21:28:05-21:28:40.
- **Repeat on e6, just after the window** (same signature):
  - Re-enable 21:31:01.96. At **21:32:36.292/.296** both lanes went 200 -> 227 at +8.51 A.
  - **Tilt6Fail 21:32:37.268-21:34:22.288.** Disarm ~21:33:10-20 (hold ~0.45 A). Power cycle 21:34:30.
- ~~An earlier e3 event at 19:03:59 matches too~~ **WRONG:** 19:03:59 is the TILT CONTROL-SENSOR HARDOVER injection (11:01-11:05 PST). It differs in the first 37 ms (see hardover entry).
- **Contrast, C2M-induced 227** (input-fault case, e3 18:44:42): also both lanes -> 227, but at ~0.62 A, with a latched single-lane C2M bit.
  **Tell them apart by the C2M bit only.** The hold current is NOT a discriminator: 227 holds 8.51 A with propulsion armed and ~0.5-0.6 A disarmed (18:44:42 was disarmed, motor 101).

### B) VP JAM: e1 VP (SCITL2 hrr306a) -- fills the former "VP jam NOT FOUND" gap
Window **2026-11-30 21:13:03-21:24:16 UTC** (13:13:03-13:24:16 PST); jam active **21:18:29.749 -> ~21:24:10.78**.
Sources: main.hrr.esharedinverterinformationmessage, equadinvertertelemetrymessage, emissiondisplayactivecrewalertsmessage,
**_hrr_id = 'hrr-0000306a'** (SCITL2; the same main.hrr.* tables as the ITL, filtered by recorder). Only 306a was analysed; 307a (green) was not cross-checked.
- **Bench note:** on SCITL2, all six EAirframePositions e1..e6 have A/B lanes on every drive, and many signals are identical to 3 decimals across stations, e.g. VP Iq -0.38 A and input 490.3 rad on all 12 lanes.
  That points to emulated plants. Signal levels (1.96 A, 72 deg) are bench-specific; the *pattern* is what transfers.
- **Injected channel, inferred from the data:** **e1 VP, both lanes.** It is the only lane pair with abnormal Iq, frozen pitch or a state change. All other stations' VP kept servoing normally.
- **Context:** propulsion armed 21:13:34-40 and flying at 750 rpm, ~240 N·m per station. VP servoing ~10-18 deg on all stations.

**Signature (high current, no motion, no fault state):**
- **Onset 21:18:29.748/.749 on e1A and e1B at the same ms.**
  - The input encoder takes a one-sample +0.6 rad step (76.69 -> 77.29 rad). It then reads a **constant 77.2859 rad** (motor locked). Output pitch is frozen at **12.8 deg**, moving only by sensor noise of +/-0.1 deg.
  - TorqueSetPoint and IqActual go from ~-0.23 A to **saturated at -1.96/-1.97 A within ~30 ms**. Both lanes have the same sign (A/B ratio 1.00).
- **Current-limit bang-bang for 3 min 41 s:** |Iq| holds at exactly **1.965 A**, and its **sign follows the FCC pitch command** crossing the frozen position (+ at 21:19:13, - at 21:19:26, + at 21:22:04).
  - That is ~8x the nominal VP servo current (~0.2-0.25 A) with **zero motion** while e3 VP keeps sweeping 2-24 deg.
- **States:** both lanes stay **200** throughout the jam. There is **NO forced hold** (no VP equivalent of tilt 227), **no 1051, no 1008, no 1007**. The motor and propulsion state stay 200.
- **Bits:** none. C2M 0, control in-line latches 0, monitor latches 0, InputEncoderStatus 0, OutputEncoderStatus 0. VariablePitchJamDetected is NULL (never populated, as on the ITL).
- **Trip = FCC-commanded isolate-to-idle, not an EI fault:** at **21:22:10.841-.843** both e1 VP lanes go 200 -> **101** at the same ms, and Iq -> 0 within ~12 ms.
  - At the same moment the FCC **zeroes propulsion torque on e1 AND on its diagonal partner e4** (both stay state 200, torque -> 0, rpm windmills to ~170-280).
  - The other four stations spin **750 -> ~990 rpm** in ~2 s.
- **CAS:** **Vp1Fail ~21:22:10 -> ~21:24:20** (5 s bucket resolution). Nothing during the 3.7 min stall (no Vp1Degd), and no Epu1/Propulsion1 alerts.
- **Jam released (end of injection) ~21:24:10.78:** with the drive still 101 and Iq 0, the blade back-drives freely. Input 77.3 -> 503.8 rad, pitch 12.9 -> **72.1 deg** in ~1.7 s (to the same 503.8 rad stop seen at idle). e1 propulsion torque rises to ~105 N·m.
- **Recovery WITHOUT a power cycle:**
  - At **21:24:18** e1 VP goes 101 -> **200** (re-admitted). It drives 72 -> 7.2 deg by 21:24:22 at ~-0.7 to -1.0 A. From 21:24:30 it tracks e3 within ~1 deg.
  - e4 propulsion torque returns at 21:24:18. **Vp1Fail clears ~21:24:20.**
  - Disarm at 21:24:30-33 (VP 101, OES 0x80000000 = output invalid at idle, normal). EpuCool#Fault/Fail at 21:24:40 are shutdown artifacts.

#### VP jam vs TILT jam
| | **Tilt jam** (ITL e3, 2026-11-24 21:25:42) | **VP jam** (SCITL2 e1, 2026-11-30 21:18:29) |
|---|---|---|
| Who detects | the **EI**: both lanes -> **227 forced hold** within 1-3 ms | **nobody in the EI**. The drive stays 200; the **FCC** isolates after ~3.7 min |
| Current | fixed +8.51 A same sign (227 hold level) | **saturated +/-1.965 A, both lanes same sign, sign follows the command** |
| End state | 227 survives disarm | **101** (isolate-to-idle). No 227, 1051, 1008 or 1007 |
| Partner action | -- | FCC zeroes propulsion on **e1 + diagonal e4**; the others go to 990 rpm |
| CAS | Tilt#Fail ~1 s after 227 | **Vp#Fail at the isolate**, none during the stall |
| Recovery | power cycle | **re-admit to 200 without a power cycle** once free |
| Bits | none | none |

#### Distinguishing table (VP)
| | Nominal | Control/input fault | Monitor/output fault | Interphase short | **VP jam** |
|---|---|---|---|---|---|
| VP state | 200 | faulted lane 101 | 200 | faulted lane **1008** | **both 200 during the stall -> both 101 at the isolate** |
| Iq | ~0.2-0.5 A, ratio 1.00 | faulted 0, healthy ~2x | ratio 1.00 | faulted 0, healthy ~2x | **both lanes pinned at the current limit (1.965 A), sign flips with the command** |
| Motion | tracks the command | healthy lane tracks | tracks | healthy lane tracks | **frozen (input constant to 1e-4 rad)** |
| Bits | none | control in-line / excitation | monitor latches + OES | none | **none** |
| CAS | -- | Vp#Degd | Epu#Fault | Vp#Degd | **Vp#Fail** (only at the isolate) |
| Recovery | -- | power cycle | self-clear / disarm | power cycle | **re-admit without a power cycle** |
- **Quick test:** both VP lanes at |Iq| equal to the current limit, same sign, for more than ~1 s, with the input encoder constant and no bits = VP jam.
  - A single lane at high Iq is not a jam. Neither is normal servo saturation while the pitch is moving.

### C) CSA jam: aileron A2 (EAirframePosition e2, CSI node 25). Window 2026-11-25 01:10-01:16 (= 11-24 17:10-17:16 PST) (valid)
- **Run:** all 10 surfaces eActive at 01:11:34.5. IsmReadmittanceReset to all at 01:11:53. 60 deg high-lift at 01:12:24-01:12:48.
- **Freeze:** A2's position stops at **-0.012 rad (-0.69 deg)** from **~01:13:34**. It stays exactly there to the end of the run.
- **Command wind-up:** from **01:13:44.85**, A2's command ramps alone, -0.5 -> **+4.4 deg**, while A1's command stays ~-0.85 deg.
  This is the FCC trying to drive the stuck surface. A2's tracking error grows to **0.088 rad = 5.0 deg** with **ZERO motion**.
- **Bits:** control/monitor delta stays **0.00** (both sensors agree the surface is stuck). Control and monitor BITs stay **true**.
  No VelocityMonitor trip and no ShutdownRequest. Feedback StateOfHealth reads 0 on all surfaces (not usable).
- **Trip:** at 01:13:53.238 A2 is last eActive. **The FCC sets Enable=false at 01:13:53.242 and the CSI is eIdle at .248.** The command snaps back to the frozen position.
- **FCC response:** A1/A3/A4 keep flying the roll inputs (to -0.37/-0.42 rad = -21/-24 deg). Ruddervators are unaffected.
- **CAS:** **Aileron2Fail 01:13:54.298 -> 01:18:00.309.**
- **Recovery:** A2 stays eIdle through disarm (others eIdle 01:16:06). An IsmReadmittanceReset at **01:17:58.456** cleared Aileron2Fail, but A2 did not
  re-activate (the system was already idle). A one-sample control-BIT false at 01:17:21.5 coincides with MaintFcs / Switch3/6Degd (likely a CSI/FCS reset, not the jam).

### VP vs tilt vs CSA
- **Tilt (dual-lane QI):** the jam is detected inside the EI. Both lanes go to 227 and keep holding a fixed torque. Only the CAS level changes (Fail).
- **CSA (simplex CSI):** the CSI raises nothing itself. The **FCC** detects the command-vs-position tracking error (~5 deg after ~9 s of wind-up) and disables the surface.
- **VP:** see the SCITL2 VP-jam sub-entry B above -- the FCC isolates it to 101 after ~3.7 min (no 227, no 1051/1008/1007).

### Distinguishing table (diff a new dataset against this)
| | Nominal | Control/input fault | Monitor/output fault | Interphase short | **Jam** |
|---|---|---|---|---|---|
| Tilt state | 200 | faulted lane 101 | 200 (both) | faulted lane 1007 | **both lanes 227, same ms** |
| Iq | shared, ratio 1.00, hold <0.3 A | faulted 0, healthy ~2x | ratio 1.00 | faulted 0 in 100 ms, healthy ~2x | **both +8.51 A same sign, ratio 1.00; ~0.46 A after disarm** |
| Motion | tracks | healthy lane tracks | tracks | healthy lane tracks | **none (0.02 deg)** |
| Bits | none | ControlSensorExcitation | monitor latches + OES | none | **none** (JamDetected NULL) |
| CAS | lab artifacts | Tilt#/Vp#Degd | Epu#Fault | Tilt#/Vp#/Propulsion#Degd | **Tilt#Fail** |
| Recovery | -- | power cycle | self-clear / disarm | power cycle | **power cycle** (227 survives disarm) |
| CSA | eActive, delta <0.5 deg | eIdle, ctrl BIT false | eIdle, mon BIT false, big delta | eIdle, both BITs true, delta 0, no wind-up | **frozen + FCC command wind-up to ~5 deg, then Enable=false -> eIdle, both BITs true, delta 0** |
- **Jam vs C2M-227:** the C2M bit (the hold current only reflects propulsion arm state).
- **Jam vs control-sensor hardover:** the hardover has ~37 ms of torque bang-bang, a +0.33 deg kick, and a persistent A/B input-encoder offset step. The jam has none.
- **CSA jam vs CSA short:** both are eIdle with BITs true and delta 0, and both raise Aileron#Fail. The jam shows **~9 s of frozen position under a rising command**
  before eIdle, plus **Enable=false from the FCC 6 ms before the eIdle**. The short went eIdle abruptly, with no wind-up beforehand.
  (Enable ordering in the short case was not checked.)


## Fault library: CONTROL (input) SENSOR HARDOVER -- tilt e3A (ITL hrr155a); VP e1A (SCITL2 hrr306a)
Sources: main.hrr.esharedinverterinformationmessage (TiltControlCoreState, TiltIqActual, TiltTorqueSetPoint, TiltCalibratedUnwrappedInputEncoder,
TiltCalibratedOutputEncoderInRadians, status/latch bits), emissiondisplayactivecrewalertsmessage. Recorder **hrr-0000155a** (ITL blue net). Times are UTC.
**Resolution:** this table is ~1 kHz per lane, so use raw samples. 100 ms buckets hide the signature.
**Not populated:** TiltCalibratedWrappedInputEncoder, the *ControlPositionSensor / *MonitorPositionSensor fields, TiltPositionSetPointInRadians (0) and TiltJamDetected.

**One-line rule:** a tilt control-sensor hardover is **NOT** detected by the sensor latches and does **NOT** isolate the lane to 101.
- One lane's input reading **steps**; it is not railed.
- The torque command (shared by both lanes) bang-bangs for ~37 ms. The actuator kicks a few tenths of a degree.
- Then **BOTH lanes go to 227** (forced hold). No in-line, C2M or monitor bit sets.
- There was **no runaway**: the 227 protection stopped it within ~37 ms. CAS Tilt#Degd + **Tilt#Fail**. Power cycle to recover.

### A) TILT control-sensor hardover: e3A. Window 2026-11-24 19:01-19:05 UTC (= 11:01-11:05 PST) (valid; hrr155a)
- **Context:** a flight run (motors 200). Tilt converted 90 -> 23.5 deg at 19:02:40-19:03:10 and was holding 23.5 deg, both lanes 200, |Iq| < 0.15 A, A/B input offset +0.12.
- **19:03:59.715, injection:** e3A's input encoder steps **164.01 -> 162.24 (-1.77 units)** in one sample. e3B is still reading true (164.41).
  - TiltInputEncoderStatus stays 0. No excitation, integrity or clipping latch sets, so it is a plausible-but-false reading, not an electrically bad one.
- **Controller response (both lanes in 200, shared TiltTorqueSetPoint):**
  - .715: **+8.51 (limit)**.
  - .723-.736: reverses to **-3.48**.
  - .751: back to +8.51.
  - Iq follows: up to +6.7 A, then -1.7 A.
- **Motion before the trip:** in ~35 ms the output moves **23.47 -> 23.79 deg (+0.33 deg)** and e3B's (true) input moves +1.9 units. e3A's (false) reading climbs back to ~164.0.
  The controller drove the real actuator until the faulty sensor read "on target". That is the chase, but it was small and stopped.
- **19:03:59.752 (e3A) / .754 (e3B):** both lanes 200 -> **227**. Each then holds +8.51 A (= the 227 hold level while propulsion is armed).
  - The output stays at 23.9 deg.
  - The **A/B input offset is now -2.28** (A 164.01 vs B 166.29) and stays there for the whole hold. That is the lasting fingerprint of the bad sensor.
- **Bits:** none. TiltControlSensorExcitation/Integrity/Clipping in-line latches 0, TiltControlMonitorComparisonFailed 0, monitor latches 0, InputEncoderStatus/OutputEncoderStatus 0.
  The output-vs-input disagreement (~0.3 deg) is far below the C2M threshold (6.8 deg).
- **Disarm** (motors 101/102 at ~19:05:30-40): the hold falls to **0.57 A** and the state **stays 227**.
- **CAS:** **Tilt3Degd 19:04:00.487-19:04:04.508** and **Tilt3Fail 19:04:00.487-19:07:34.167** (0.73 s after 227).
- **Recovery:** 227 persists until the **e3 power cycle at 19:07:50-53** (91/95 -> 101). Then the usual reboot artifact (Epu3/Vp3/Propulsion3 Degd/Fail flicker 19:07:30-19:08:05).
- Other stations (e1/e6 real, e2/e4/e5 emulated) keep flying; e1/e6 tilt continue reconversion to 90 deg.

### B) VP CONTROL-SENSOR HARDOVER: e1A (SCITL2 hrr306a) -- fills the former "AWAITING DATA" gap
Window **2026-12-02 01:14:01-01:17:14 UTC** (2026-12-01 17:14:01-17:17:14 PST). Event **01:14:13.560**.
Sources: main.hrr.esharedinverterinformationmessage, equadinvertertelemetrymessage, emissiondisplayactivecrewalertsmessage, **_hrr_id = 'hrr-0000306a'** (SCITL2). 307a was not cross-checked.
- **CORRECTION to the committed text:** "306a in the window shows nominal VP only" was WRONG. It came from a coarse summary. The fine data shows the event below on e1. (The note that 306a/307a lack the ITL e6A VP-short event still stands.)
- **Bench note:** the plants look emulated (identical values across stations), as in the SCITL2 VP jam. Levels are bench-specific.
- **Injected channel, inferred from the data:** **e1, lane A's VP input (control) sensor.** Only e1 deviates. e1B's input keeps tracking the real motion, while e1A's freezes.

**Pre-event (nominal):** a fleet-wide commanded pitch slew of 30 -> 60 deg at 01:13:58-01:14:08. e1 matches e3/e4 within 0.2 deg. Both e1 lanes are 200 with Iq ~-0.33 A each and A/B inputs agree (419.3 vs 419.6 rad).

**Signature:**
- **01:14:13.560, sensor step + freeze:** e1A's input drops ~3 rad in 10 ms (418.53 -> 415.83 rad) and then reads a **constant 415.8268 rad**. It is frozen: it no longer follows the shaft. The wrapped-input field is 0 on this bench, so railing can't be confirmed; "stuck at a false low value" fits.
  - No bits on any lane at any time: InputEncoderStatus 0, OES 0, C2M 0, control in-line latches 0, monitor latches 0.
- **Runaway toward the false target, SAME ms:** the shared torque command on both lanes goes from -0.34 to **+1.96 A (the current limit) at 01:14:13.560-.563**. Iq follows within ~10 ms, both lanes the same sign.
  - The actuator runs away in the positive (coarse) direction. e1B's (true) input goes 418.85 -> 464.5 rad and the output **59.9 -> 64.6 deg in ~257 ms under power**.
  - The A/B input disagreement grows ~0 -> ~49 rad. A's reading never moves.
- **Trip = isolate both lanes to idle: 01:14:13.817 (B) / .818 (A), both 200 -> 101**, ~258 ms after the step. Iq -> 0 at once.
  - **There is no 227, no 1051, no 1008, no 1003/1004.** Motor and propulsion state stay 200.
  - The blade keeps **coasting unpowered to the 72.1 deg stop** by 01:14:14.2 (B input 503.8 rad = the same stop as the VP jam release). That is **+12 deg total** from the trip point.
  - **A persistent A/B input offset remains: 415.83 vs 503.8 rad (~88 rad).**
- **FCC / propulsion response (01:14:12-14):** propulsion torque goes to **0 on e1 and on its diagonal partner e4** (both stay 200; e1 windmills to ~120 rpm). The others pick up load (e2 305 -> 470 N·m). This is the same e1+e4 pairing as in the SCITL2 VP jam.
- **CAS:** **Vp1Degd 01:14:15-01:14:20 -> Vp1Fail from 01:14:15**, still active at 01:18:30 (5 s buckets). No Epu1/Propulsion1 alerts.
- **Re-admit attempt fails, 01:17:10.2-01:17:11.7:** both lanes go 101 -> **200**. With A's input still frozen at 415.86, the loop immediately commands **+1.965 A into the stop** (pitch 72.1 -> 72.34 deg). Both lanes go back to **101** after ~1.4 s.
  - Contrast with the VP jam, where re-admit succeeded once the shaft was free.
- **Recovery:** not achieved in the window. Disarm 01:17:25-30 (motors 101/102, OES 0x80000000 at idle = normal). e1 VP is still 101, Vp1Fail still active, and A still reads 415.9 (B 503.8) at 01:17:30.
  - No power cycle seen through 01:18:30. EpuCool#Fault/Fail at 01:17:35-45 are shutdown artifacts.

#### VP hardover vs TILT hardover vs VP input-resolver
| | **Tilt hardover** (ITL e3, 2026-11-24 19:03:59) | **VP hardover** (SCITL2 e1A, 2026-12-02 01:14:13) | **VP input-resolver / excitation** (ITL e3A, 2026-11-24 23:14:45.9) |
|---|---|---|---|
| Sensor | one lane's input steps; persistent A/B offset | one lane's input steps ~3 rad then **freezes**; A/B offset grows to ~88 rad | one lane's excitation fails (electrically detectable) |
| Bits | none | **none** | **VariablePitchControlSensorExcitationInLineMonitorLatched** (C2M later, as a consequence) |
| Lead-in | ~37 ms torque bang-bang, +0.33 deg kick | **~258 ms full-current (+1.96 A) runaway, +4.7 deg powered, +12 deg total to the stop** | none: the lane drops at the latch |
| Trip | **both lanes 227** (forced hold, +8.51 A) | **both lanes 101** (isolate to idle, 0 A) | **faulted lane only 101**; healthy lane stays 200 and carries the load (Iq ~2.6x) |
| Actuator after | held where it stopped | **unpowered, back-driven to the 72 deg stop** | keeps tracking commands on one lane |
| Propulsion | -- | **e1 + diagonal e4 torque -> 0** | unaffected |
| CAS | Tilt#Degd + Tilt#Fail | **Vp#Degd -> Vp#Fail** | Vp#Degd only |
| Recovery | power cycle (227 survives disarm) | **re-admit fails** (frozen sensor -> saturate -> 101 again); not recovered in the window | power cycle |
- **Discriminator vs VP jam (same bench, same e1):**
  - Jam: the input is constant AND the output is frozen. Saturated current for minutes, still 200, sign follows the command.
  - Hardover: one lane's input is constant while the **other lane's input and the output run away**. Isolated to 101 in ~0.26 s.
- **Rule:** both VP lanes at the current limit, same sign, with a **growing A/B input disagreement and real motion toward a stop, no bits** -> VP control-sensor hardover. Expect 101 on both lanes within ~0.3 s, Vp#Fail, and FCC zeroing of that station plus its diagonal.

### Distinguishing table (diff a new dataset against this)
| | Nominal | Input-resolver fault (excitation) | Monitor/output fault | Interphase short | Jam | **Control-sensor hardover** |
|---|---|---|---|---|---|---|
| Tilt state | 200 | faulted lane **101** | 200 both | faulted lane 1007 | both **227** | both **227** |
| Lead-in before state change | -- | ~50 ms, little motion | -- | <100 ms | **none: 227 within 1-3 ms of torque saturating** | **~37 ms bang-bang (+8.51/-3.5/+8.51) and a +0.33 deg kick** |
| Input A/B offset | stable (~0.1) | (not measured) | stable | -- | **unchanged** (0.03) | **steps on one lane (-1.77), leaves -2.28** |
| Bits | none | ControlSensorExcitation latch, IES 128 | monitor latches, OES 130 | none | none | **none** |
| Iq after | shared | healthy lane carries | ratio 1.00 | healthy lane carries | 227 hold 8.51 A (armed) / ~0.5 A (disarmed) | same as jam |
| CAS | -- | Tilt#Degd | Epu#Fault | Tilt#Degd | Tilt#Fail | **Tilt#Degd (4 s) + Tilt#Fail** |
| Recovery | -- | power cycle | self-clear/disarm | power cycle | power cycle | power cycle |
- **Hardover vs excitation-type input fault:** the excitation fault is electrically detectable (in-line latch), so only that lane drops to 101 and the other keeps flying.
  A hardover reading passes all sensor-health checks. The two lanes then disagree, so the station goes to 227 on BOTH lanes.
- **Hardover vs jam:** the end state is identical. The difference is the 37 ms lead-in (torque reversal plus real motion) and the persistent A/B input offset.
- **227 hold current is NOT a fault discriminator.** It is 8.51 A with propulsion armed and ~0.5-0.6 A disarmed in every 227 case (jam, hardover, and the C2M-latched case at 18:44:42, which was disarmed at 0.62 A).
- **User expectation check:** "hard slew/runaway toward the railed value" was NOT seen. The reading stepped (not railed) and motion was +0.33 deg before 227.
  A larger hardover, or one with the 227 path disabled, might differ. This is one sample.


## Fault library: POWER / SYSTEM-LEVEL faults (ITL hrr155a) -- HV DC link open, PoDL loss, dual tilt channel loss, loss of battery, triple inverter
Sources:
- **main.hrr.equadinvertertelemetrymessage** (per QI lane, ~10 Hz): PropulsionDriveState / TiltDriveState / VariablePitchDriveState / PumpfanDriveState,
  DcBusVoltage, PropulsionPhaseCurrent, MotorTorque, PropulsionMotorSpeedInRpm, Tilt/VariablePitchMotorTorqueCurrentIq.
- esharedinverterinformationmessage (tilt/VP detail) and emissiondisplayactivecrewalertsmessage (CAS).
- (equadinverterdclinkfeedbackmessage, PropDc*/TripleDc*, has **no rows on hrr155a**.)
- Times are UTC; the analysis used 2-5 s buckets plus raw samples at transitions.

**New state identified: 1090 = QI lost its HV DC link.** All four drives on the QI (propulsion, tilt, VP, pumpfan) enter it together.
This explains the 1090 previously seen on emulated stations e2/e4/e5.

### A) HV DC LINK OPEN (loss of HV to one QI): **e6B**. Window 2026-11-25 17:28:27-17:33:10 UTC (= 09:28:27-09:33:10 PST) (valid)
- **Context:** HV up at 17:28:40-46 (14 V -> 647 V on all lanes). Tilt/VP enabled 17:29:02. Motors armed 17:29:20. Flying, ~750 rpm, both e6 lanes sharing (22 A / 65 N·m each).
- **Onset, between 17:31:06.982 and 17:31:07.078:**
  - e6B DcBusVoltage **646 -> 349 V in one sample**.
  - e6B PropulsionDriveState 200 -> **1090** at .078. Tilt, VP and Pumpfan 200/205 -> **1090** at .178 (100 ms later).
- **Electrical signature, e6B:**
  - The bus decays to 296 V (by ~17:31:08), then **~213 V and holds while the prop windmills** (rectified back-EMF through the body diodes, consistent with SDD §7.6.1).
  - It reaches 3 V once the prop stops (~17:35).
  - e6B PropulsionPhaseCurrent **freezes at ~273 A** with MotorTorque -64 N·m. That is constant regardless of rpm, so treat it as stale/invalid, not real current.
- **Healthy lane:** **e6A stays 200 on all four drives and carries the station alone.**
  - Torque 65 -> 193 -> 335 N·m within 300 ms. Later up to **~540 N·m / 195 A** at 1,225 rpm, vs ~290-360 N·m per lane on healthy stations.
  - Station rpm is held, matching the other stations. The e6A bus stays 637-648 V.
  - e6 tilt and VP keep working on the A lane.
- **Scope:** ONE QI (e6B), all four of its drives. No other station or lane changed state, so there was **no cascade**. No Batt alert.
- **Bits:** no tilt/VP sensor latches (a power fault, not a sensor fault).
- **CAS:** **Propulsion6Degd + Tilt6Degd + Vp6Degd + EpuCool6Fault from 17:31:05**, persisting to the end of the window. **No Epu6Fail/Fault.**
- **Recovery:** e6B stays 1090 through disarm (e6A 102/101 at 17:33:08-11) and the end-of-test HV-off (17:33:21-24, all buses -> 14 V).
  Data stops at 17:36:00. **Back at 101 when the lab restarts at 17:52:05**, so it was cleared by a power cycle/restart, not in-run.

### B) LOSS OF REDUNDANT PoDL INPUTS TO A QI: e3A (ITL) -- 2026-11-24 23:43 UTC, CONFIRMED 11-24 by Zoe
(The old entry used the spreadsheet window 2026-11-25 16:29:19-16:36:35 UTC / 08:29 PST. That window actually holds a DUAL TILT CHANNEL LOSS on e3, a duplicate
of the dual-tilt signature. Keep the dual-tilt-loss entry as its own signature and drop the mislabeled PoDL text.)

#### Event detail -- **e3A** (ITL). Window **2026-11-24 23:42:50-23:49:00 UTC** (= 15:42:50-15:49:00 PST), event 23:43:11-23:44:31 (confirmed by Zoe)
Sources: main.hrr.equadinvertertelemetrymessage and esharedinverterinformationmessage on **both** recorders, **hrr-0000155a (blue)** and **hrr-0000156a (green)**;
emissiondisplayactivecrewalertsmessage. Context: flying, 750 rpm, e3A/e3B ~297 N·m each.
- **Signature = SILENCE, not a fault state.** e3A loses both of its redundant PoDL (power-over-data) feeds, one per network, one after the other.
  - **Blue-net feed lost first:** last e3A message on hrr155a at **23:43:11.323** (shared-info at .361).
  - **Green-net feed lost 3.1 s later:** last e3A message on hrr156a at **23:43:14.420**. Its final samples are still state 200, 646-648 V and ~297 N·m, so nothing degraded beforehand.
  - **Dark duration:** **79.6 s on blue, 76.5 s on green.** No messages at all from any of e3A's four drives (propulsion, tilt, VP, pump). No fault code is emitted.
  - **e3B and the other 10 lanes are uninterrupted on both nets.**
- **HV bus: NOT collapsed.** It reads 645-649 V up to the dropout and **650 V in the first sample after power returns**. The HV DC link was never the problem.
- **Healthy lane / fleet:**
  - e3B stays 200 on all four drives. It does not immediately double its torque (296 N·m at 23:43:12).
  - **All stations spin 750 -> ~990 rpm within ~4 s** (the FCC fleet response to a lost QI). e3B then carries up to 658 N·m at 1,173 rpm.
- **CAS, in step with each feed loss:**
  - **Epu3Degd 23:43:15.286, Epu3Fault 23:43:15.487** (once both feeds are gone, the QI is missing).
  - **Switch3Degd 23:43:17.287-21.490** (~6 s after the blue loss) and **Switch6Degd 23:43:20.282-23.509** (~6 s after the green loss). These are the ESC/PoDL ports, one per network.
  - No Tilt3/Vp3/Propulsion3 alerts while dark.
- **Power returns, 23:44:30.951 (blue) / .952 (green), simultaneously on both nets:**
  - e3A **self-boots 1008 -> 91** (23:44:31.050), then propulsion **1092** at 23:44:31.852 and all four drives **1092** at 23:44:31.951. Bus 650 V.
  - **1092 = QI rebooted mid-session; it does NOT rejoin control.** CAS Propulsion3/Tilt3/Vp3Degd from 23:44:32.288.
- **Recovery:**
  - e3A stays 1092 through disarm (e3B 102 at 23:45:45, 101 at 23:45:52, tilt/VP 101 at 23:46:03).
  - Then the **e3 power cycle at 23:48:47.9-23:48:51.5** (both lanes 1008 -> 91/95 -> 101). Epu3Fail 23:48:32-23:49:58 during the cycle.
- **Scope:** one QI, all four drives. Bus up, partner lane fine, no cascade beyond the fleet rpm/torque re-allocation.

#### How to tell the three "whole-QI / whole-actuator" losses apart
| | **PoDL loss** (this entry) | **HV DC link open** (e6B, 2026-11-25 17:31:07) | **Dual tilt channel loss** (e6 16:54:50 / e3 16:34:20, 2026-11-25) |
|---|---|---|---|
| What is lost | LV/comms power to one QI (both network feeds, ~3 s apart) | HV to one QI | both tilt control channels of one station |
| Telemetry | **STOPS** (no messages, ~77-80 s) on blue AND green | continues at 10 Hz | continues |
| DcBusVoltage | **stays up** (650 V on return) | **collapses** 646 -> 349 V in one sample, ~213 V while windmilling, 3 V once stopped | unchanged |
| Drive states | none while dark; **1008 -> 91 -> 1092** on power return | **1090** on all four drives (100 ms apart) | **1007** on tilt only, lane A then lane B ~4.3 s later; propulsion 200 with torque -> 0 |
| Partner | other QI carries the station; fleet rpm 750 -> 990 | other QI carries the station (torque ~2x+) | none left for tilt; station thrust zeroed; fleet re-allocates |
| CAS | **Epu#Degd + Epu#Fault, Switch#Degd per network** | Propulsion#/Tilt#/Vp#Degd + EpuCool#Fault (no Epu#) | Tilt#Degd -> **Tilt#Fail** |
| Recovery | power cycle (1092 does not rejoin) | power cycle / lab restart | power cycle |

### C) DUAL TILT SERVO-ACTUATOR CONTROL CHANNELS LOSS: **e6**. Window 2026-11-25 16:51:19-16:57:40 UTC (= 08:51:19-08:57:40 PST) (valid)
- **Context:** wing-borne cruise. Tilt -0.4 deg, ~295 rpm, e6 ~880 N·m station torque.
- **Lane 1 -- 16:54:49.941:** e6A TiltControlCoreState 200 -> **1007**, Iq -> ~0. CAS **Tilt6Degd 16:54:51.300**. e6B keeps the tilt (200) for 4.4 s.
- **Lane 2 -- 16:54:54.348:** e6B tilt 200 -> **1007**. Both channels are now lost. CAS **Tilt6Fail 16:54:55.301**.
- **Station consequence:** e6 PropulsionDriveState **stays 200 but torque -> 0** (FCC zero-thrust on a station with no tilt control; 880 -> 175 -> 0 N·m by 16:54:56).
  e6 rpm sags 294 -> 248. The other stations' torque swings (+920 -> -980 N·m) as the FCC re-allocates.
- **Unaffected:** e6 VP and pumpfan stay 200/205, and the e6 DC bus stays at 645-648 V. No sensor bits: no C2M, in-line or monitor latch, IES/OES 0. The tilt holds at -0.4 deg.
- **Scope:** both tilt channels of ONE station (two QIs, tilt drive only). Propulsion, VP and HV are intact. No cascade to other stations.
- **Recovery:** 1007 persists through disarm (16:57:26-28) and HV-off (16:57:38-42) until the **e6 power cycle at 16:59:21-25** (91/95 -> 101). Then the reboot artifact
  (Epu6/Propulsion6/Vp6 Degd/Fail 16:59:04-36).
- **Repeat in window B (e3):** e3A -> 1007 at 16:34:20.153, e3B at 16:34:24.404 (4.25 s apart), during conversion (tilt 53.6 deg, 750 rpm).
  e3 torque -> 0 (529 -> 123 -> 0 N·m) and rpm 750 -> ~200. **e1/e6 spin 750 -> ~990 rpm.** Tilt3Degd 16:34:21.298, Tilt3Fail 16:34:25.294.
  Recovery: e3 power cycle 16:37:48-50.
- **NOTE for the short entry:** 1007 is NOT unique to an interphase short. Dual channel loss produces 1007 on each tilt lane.
  - Short = **one** lane -> 1007 and the other lane carries on.
  - Dual loss = **both** lanes -> 1007 a few seconds apart, the station's thrust is zeroed, and Tilt#Fail.

### D) LOSS OF BATTERY: **Battery 2 -> QIs e1A + e3A + e6B, plus CSIs A2, R3 and R6**. Window 2026-11-25 19:17:48-19:30:33 UTC (= 11:17:48-11:30:33 PST) (valid)
Extra sources: eaileronfeedbackmessage / eruddervatorfeedbackmessage (DcBusVoltage, DcBusVoltageRemoteBit, EOperationalState).
- **Scope = one battery's whole load set:** **one QI on each real station** (e1A, e3A, e6B) and **three CSAs** (A2, R3, R6).
  This matches SDD §8.6.1/§8.9: each pack's DC link feeds 3 EPUs, one QI each, and any single battery loss still leaves every EPU powered by its other QI.
  The emulated stations e2/e4/e5 were unaffected.
- **Precursor:** **SwitchFailB3 19:23:58.236, SwitchFailB2 19:23:59.240, SwitchFailB1 19:24:00.239** (all three blue-net ESCs) and Switch2Degd 19:23:59-19:24:42, ~80 s before the HV droop.
  Whether these are part of the injection or a separate event is not determinable from the HRR.
- **HV droop (all three QIs together):** first sample < 630 V at **19:25:19.000-.053**. Then 640 -> 597 -> 546 -> 449 -> **331 V by 19:25:28**.
  The healthy-battery QIs (e1B/e3B/e6A) stay at 647-650 V.
- **Stage 1 -- propulsion offload, 19:25:29.044 (e1A) / .054 (e6B) / .100 (e3A):** PropulsionDriveState 200 -> **1003**.
  - Torque -> ~0. Tilt, VP and pump on those QIs stay 200/205.
  - The partner lanes carry the props. **All stations spin up 750 -> ~994 rpm** (fleet OEI-type response, as in B/C/PoDL).
  - The faulted QIs' bus is held ~350-420 V by the windmilling motors.
  - CAS **Propulsion3Degd 19:25:29.402, Propulsion1/6Degd 19:25:30.241, Batt2Fail 19:25:30.241**, then **Batt2Fire 19:25:36.238** (to end) and Batt2Hot 19:25:48.
- **Stage 2 -- full QI shutdown, 19:26:35.0-.16:** all four drives on e1A/e3A/e6B -> **1004**.
  - Coincides with a bus excursion to **562-721 V** on those QIs (props at ~1,120-1,165 rpm).
  - **At the same instant (19:26:34.97) CSAs A2, R3 and R6 go eActive -> eIdle.** Their CSI DC bus had also sagged to 327-329 V and spiked to 737-753 V.
    DcBusVoltageRemoteBit stayed true.
  - CAS **Tilt1/3/6Degd + Vp1/3/6Degd 19:26:36.236**, **Aileron2Fail 19:26:36.236**, **Rudrvator3Fail 19:26:35.404**, Rudrvator6Fail 19:26:36.
  - Tilt/VP keep working on the B/A partner lanes (Degd, not Fail).
- **States learned:** with a lost battery, **1003 = propulsion offloaded** (QI still up) and **1004 = QI fully shut down**.
  - Probably (INFERRED from the one-QI-per-station pattern; the bus sag was not checked) explains the earlier unexplained 1004 episodes: 2026-11-25 18:49 (e1B/e3B/e6A, i.e. the OTHER battery's set) and 19:26, plus 11-20 21:44.
  - (The 11-20 e3 VP 1003 that Zoe logged as an intentional operator action is unaffected.)
- **Recovery:**
  - The 1004 QIs stay down through landing/disarm (partners 102/101 at 19:30:12-24). The bus falls to ~10-25 V once the props stop.
  - **Power cycle 19:36:56-19:37:02** (1008 -> 91/95 -> 101), with a second reboot at 19:40:33-37. Batt2Fire stays latched to the end of the window.

### D2) LOSS OF BATTERY 4: **Battery 4 -> QIs e1B + e3B + e6A, plus CSIs R1, R4 and A4**. Event 2026-11-25 18:41:37-18:55:32 UTC (= 10:41:37-10:55:32 PST)
**MIRROR of D) Loss of Battery 2:** same two-stage signature, on the OTHER QI set (the B lanes of e1/e3 and the A lane of e6) and a different trio of CSAs.
Provenance / confidence: added from the TR16 ITL re-review (Polarion S4SYSV-4005), recorder hrr155a.
- **The signature is HIGH confidence:** it was observed directly in the HRR.
- **The link to S4SYSV-4005 is MEDIUM confidence:** it was matched by fault TYPE only. The Polarion execution time (2026-12-03 04:11) falls in the ITL recorder gap (2026-11-25 19:55 to 12-03 17:47), so this event is not tied to that execution's run sheet.

Sources: equadinvertertelemetrymessage, eaileron/eruddervatorfeedbackmessage, emissiondisplayactivecrewalertsmessage.
- **Scope = one battery's whole load set:** one QI on each real station (**e1B, e3B, e6A**) and three CSAs (**R1, R4, A4**).
  - It is the complement of Battery 2's set (e1A/e3A/e6B, A2/R3/R6).
  - The partner QIs (e1A/e3A/e6B) stay at 641-655 V.
- **Precursor:** **SwitchFailG2/G3 18:41:00, SwitchFailG1 18:41:08** (all three green-net ESCs), ~30 s before the HV droop.
  - Battery 2 had blue-net SwitchFailB1-B3 ~80 s before its droop.
  - As with Battery 2, the HRR can't tell whether these switch faults are part of the injection.
- **HV droop (all three QIs together):** first sample < 630 V at **18:41:37.835 (e1B) / .840 (e3B) / .848 (e6A)**.
  - 644 -> 568 -> 518 -> 467 -> ~450 V by 18:41:44, ~400 V at 18:41:48, then ~281 V from 18:41:54.
- **Stage 1 -- propulsion offload:**
  - Torque on the three QIs -> ~0 at **18:41:44.95-18:41:45.05** while the drive state is still 200.
  - PropulsionDriveState goes 200 -> **1003** at **18:41:48.639 (e1B) / .640 (e3B) / .646 (e6A)**. Tilt, VP and pump stay 200/205.
  - The partner lanes pick up the load (e1A torque ~600 -> ~880 N·m) with rpm held at ~520-525 (this run did not show the Battery 2 750 -> ~994 rpm spin-up at this point).
  - CAS **Propulsion1/3/6Degd 18:41:49, Batt4Fail 18:41:49-56, Batt4Fire 18:41:56-18:54:14, Batt4Hot 18:41:59**, Batt4EstInvalid from 18:42:00.
  - Epu1-6Hot appear 18:42:01-18:48 (all stations) and Epu5Overtemp 18:42:42-18:43:08.
- **Stage 2 -- full QI shutdown, 18:49:27.797-.984:** all four drives on e1B/e3B/e6A -> **1004**.
  - Coincides with a bus excursion to **707-748 V** on those QIs (props at ~1,140 rpm). The bus then falls to ~14 V.
  - **At the same instant, CSAs R1/R4 (18:49:27.775) and A4 (.785) go eActive -> eIdle** with both BITs still true. Their CSI bus spiked to 755-764 V; the sag was not checked.
  - CAS **Tilt1/3/6Degd + Vp1/3/6Degd 18:49:28**, **Rudrvator1Fail + Rudrvator4Fail + Aileron4Fail 18:49:28**, EpuCool1/3/6Fault.
  - Tilt/VP keep working on the partner lanes (Degd, not Fail). BattIsolationFail 18:50:37.
- **Recovery:**
  - The 1004 QIs stay down through disarm (partners 102 at 18:50:10, 101 at 18:50:17; fleet-wide CSA eIdle at 18:50:29.56 is the normal shutdown). Batt4Disconnected 18:55:43.
  - **Power cycle 18:55:26.855 (e1B), 18:55:30 (e6A), 18:55:31.4 (e3B)**: 1008 -> 91/95 -> 101.
  - The CAS at 18:55:28+ (Epu#Fault, Tilt2/4/5Fail etc.) is reboot artifact.
- **Confirms the D) inference:** the "earlier unexplained 1004 episode 2026-11-25 18:49 (e1B/e3B/e6A)" noted under Battery 2 IS this Battery 4 loss. Batt4Fail/Fire confirm it.
- **Tell Battery 2 vs Battery 4 apart by QI set** (A-side e1A/e3A/e6B vs B-side e1B/e3B/e6A), **by CSA trio** (A2/R3/R6 vs R1/R4/A4), **by ESC net** (SwitchFailB# vs SwitchFailG#), and by the **Batt#** CAS number.

### E) TRIPLE INVERTER FAILURE: **e3A triple-inverter board (VPA + tilt + pumpfan inverters)**. Window 2026-11-10 23:06:55-23:12:24 UTC (= 15:06:55-15:12:24 PST) (valid; hrr155a covers 11-10)
- **The "3 inverters":** per SDD §7.6.1, each QI has a propulsion power board plus a **triple inverter board** (VPA, tilt and pump/fan motors) on a shared DC link.
  Here the triple board on e3A failed. The **propulsion inverter on the same QI kept running**.
- **Sequence on e3A, ~2.5 s apart** (context: flying, ~272 rpm, e3A ~350 N·m):
  - **23:09:28.952** VariablePitchControlCoreState 200 -> **1007** (VP Iq -> 0).
  - **23:09:31.498** TiltControlCoreState 200 -> **1007**.
  - **23:09:34.203** PumpfanDriveState 205 -> **1007** (pump Iq -> 0).
- **Propulsion:** e3A PropulsionDriveState **stays 200** and keeps producing ~280-350 N·m, so station thrust is preserved. The DC bus is a steady 649-651 V.
- **Healthy lane:** e3B stays 200/205 on all four drives and carries VP, tilt and pump/fan alone (the dual-wound pump/fan keeps turning at ~4,600-4,800 rpm).
- **Bits:** no tilt/VP C2M, in-line or monitor latches (same as the short and dual-loss cases: an inverter-side fault, not a sensor fault).
- **CAS:** **Vp3Degd 23:09:30.557, Tilt3Degd 23:09:32.556, EpuCool3Fault 23:09:34.564** (one alert per lost inverter, in failure order).
  **No Propulsion3 alert and no Epu3 alert** until the reboot.
- **Scope:** ONE QI, 3 of its 4 drives (everything on the triple board). No other station affected, no cascade.
  (Epu1/Tilt1/Vp1 alerts at 23:05:00-23:06:20 are an e1 reboot artifact before the window.)
- **Recovery:** sticky. 1007 persists through disarm (23:12:04-06) until the **e3 power cycle at 23:12:53-56** (1008 -> 91/95 -> 101). Reboot-artifact Epu3/Propulsion3/Tilt3/Vp3 alerts 23:12:37-23:13:08.
  Re-enable at 23:14:29 is nominal (VP homing 196-198 -> 200, pump 211-213 -> 205), and propulsion re-arms at 23:15:03.

### State-code summary learned from this batch
| State | Meaning (inferred from these injections) |
|---|---|
| **1007** | per-drive inverter fault (tilt, VP, pumpfan or propulsion). Seen for interphase short, dual tilt channel loss and triple-inverter failure. **Not short-specific.** |
| **1008** | VP short (earlier batch); also the first sample of every reboot |
| **1090** | QI lost its HV DC link (all four drives) |
| **1003** | propulsion offloaded (zero torque) after HV droop / battery loss; QI still alive. (Also the intentional operator action on 11-20, which is indistinguishable in telemetry.) |
| **1004** | QI shut down after battery loss (all four drives) |
| **1092** | QI rebooted mid-session after its power/PoDL returned; does not rejoin control |

### Distinguishing table: system-level vs single-channel faults (diff a new dataset against this)
| | Scope | Electrical root | States | Partner lane | Bits | CAS |
|---|---|---|---|---|---|---|
| Input/monitor resolver, hardover, jam (earlier) | one actuator (tilt OR VP), 1-2 lanes | none | 101 / stays 200 / 227 | carries / both 227 | sensor latches (except jam/hardover) | Tilt#/Vp#Degd or Fail, Epu#Fault |
| Interphase short (earlier) | one drive on one QI | none | 1007/1008 on that drive | carries | none | X#Degd |
| **HV DC link open** | **one QI, all 4 drives** | **QI DcBusVoltage 646 -> 349 V in 1 sample**, ~213 V while windmilling | **1090** x4 | carries the whole station (torque ~2x+) | none | Propulsion#/Tilt#/Vp#Degd + EpuCool#Fault, no Epu# |
| **PoDL loss** (ref 11-24 23:43) | **one QI, all 4 drives** | none: **telemetry stops** (no messages) | none while dark; **1092** after power returns | carries; fleet rpm 750 -> 990 | none | **Epu#Degd + Epu#Fault, Switch#Degd** |
| **Dual tilt channel loss** | **both tilt lanes of one station** | none | tilt 1007 on lane 1, then lane 2 ~4.3 s later | none left (tilt) | none | Tilt#Degd -> **Tilt#Fail**; station thrust -> 0, fleet rpm up |
| **Loss of battery** | **one QI on each of 3 stations + 3 CSAs** | **3 QI buses sag together 640 -> 331 V over ~10 s** | **1003** (prop) -> **1004** (all) ~66 s later; CSAs eIdle | carry every station; fleet rpm 750 -> 994 | none; CSI DcBusVoltageRemoteBit stays true | **Batt#Fail/Fire**, 3x Propulsion#Degd, then 3x Tilt/Vp#Degd, Aileron#/Rudrvator#Fail; SwitchFailB1-3 ~80 s before |
| **Triple inverter** | **one QI, 3 of 4 drives** (VP, tilt, pump) | none (bus steady) | 1007 on VP -> tilt -> pump ~2.5 s apart; **propulsion stays 200** | carries VP/tilt/pump | none | Vp#Degd, Tilt#Degd, EpuCool#Fault in sequence; no Propulsion#/Epu# |
- **Rule of thumb:** count the drives and QIs that change together, then look at DcBusVoltage and message continuity.
  - All 4 drives on 1 QI: HV (bus collapses) or PoDL (messages stop).
  - 3 drives: triple board.
  - Both lanes of one actuator: dual channel loss.
  - 3 QIs on different stations at once: battery.
- **Common:** none of the system faults set tilt/VP sensor latches, all are sticky until a power cycle, and all trigger the fleet-level FCC response (rpm increase / re-allocation) when a station loses thrust.

### Window flags
- **A, C, D, E:** valid as stated.
- **B (PoDL): CONFIRMED 11-24 by Zoe.** The real PoDL event is e3A at 2026-11-24 23:43:11 UTC (15:43 PST) -- both network feeds lost ~3.1 s apart, QI dark ~79 s, bus up, reboot to 1092. The spreadsheet's 11-25 08:29 window was a dual-tilt loss (same as C).

## Reference case: EPU OPERATION WITH LOSS OF FCC(s) -- NOMINAL (PASSED) -- S4SYSV-4839, ITL hrr155a, window 2026-11-25 17:59:43-18:07:12 UTC (= 09:59:43-10:07:12 PST)
Sources: main.hrr.equadinvertertelemetrymessage and emissiondisplayactivecrewalertsmessage, _hrr_id = 'hrr-0000155a'. Green 156a shows the same CAS at the same times.
- **Bench note (registry-confirmed by Zoe 2026-12-04):** on ITL, 1125e = SIMULATION net (hrr-0001125e) and 1125f = emulation net. Only inverters **1/3/6 are real**; 2/4/5 are emulated.
- **Network context** (power_network_expert review, PASSED): FCC1 PoDL cut ~18:03:35 and FCC2 ~18:04:39 (Blue then Green each time). FCC3 alone carried the EPU command path to landing.
- **GOOD (what a pass looks like):**
  - **Command-source loss is invisible in the EPUs.** At the FCC1 loss (18:03:35-41) and the FCC2 loss (18:04:39-42), torque holds at 428-461 N.m (+/-5 noise) and rpm at 289-300 on all six stations.
  - Phase current peaks at 172-175 A (unchanged), and the bus stays at 637-646 V with no sag or overshoot. No drive leaves 200 before the landing disarm; no latch bits.
  - The smooth ~+25 N.m all-station rise at 18:04:36 (before the FCC2 cut) is a commanded change, not a transient. The 18:04:48 Switch6Degd (network) causes no EPU response.
  - **Doublet response is unchanged between 2 FCCs and FCC3 only:**

    | Doublet | Peak phase current | e4 | e1 |
    |---|---|---|---|
    | 18:03:54.0 | 261 A | up to 663 N.m | down to 319 N.m |
    | 18:05:01.25 | 256 A | up to 653 N.m | down to 316 N.m |

    Both have the same reversal shape (e1 up to 570/644 N.m), rpm swings of only ~+/-20, and settle within ~3 s. Real (e1/e3/e6) and emulated (e2/e4/e5) stations are consistent.
  - **CAS:** FcsChFail 18:03:40 -> FcsChFailDual 18:04:42. No Epu#/Propulsion# alerts in flight. Switch1Degd is present from the window start; Switch6Degd is brief (18:04:48-52).
  - **MaintEpu + MaintFcs at 18:07:10.79 = normal end-of-run posting.** They come ~0.7 s after the all-station disarm (200 -> 102 at 18:07:10.087), together with the door alerts.
    - On the 11-24/25 ITL runs, MaintEpu/MaintFcs routinely appear ~1 s after disarm (e.g. disarm 18:32:19 -> MaintEpu 18:32:20; 19:05:37 -> 19:05:38).
    - MaintFcs fits the FCC losses. Which item MaintEpu refers to isn't in CAS; check the maintenance-message log if needed.
- **BAD (what would change the verdict):** a torque or rpm step at the FCC-loss instant, any drive leaving 200, latch bits, Epu#/Propulsion# CAS before disarm, or a doublet on FCC3 only that is larger or slower than the 2-FCC doublet.
- **Caveat:** DriveMotorTorqueCommandInNewtonMetre is NULL on this bench, so tracking is judged by comparing doublets, not by command-vs-actual error.
- **Verdict:** consistent = true. The EPU-internal data supports PASSED.

## Reference note: ITL ACTIVE LOAD SYSTEM (ALS) -- researched 2026-12-04 (read-only)
Sources: JBM08241 ITL Operating Handbook Rev A (SharePoint, rev 2026-12-02) §2.1.4, §2.1.7/2.2.4 (E-stop/stack lights), §2.2.8, §3.2.6.1-3.2.7, App E checklist; Slack #itl_wp-g_active-loading-system (C02T6NH9YK1, the dedicated ALS channel), #integration-test-lab, #itl_test-planning, #itl_test_data_review, #itl-personnel-schedule-informal.
- **What it is:** an ITL-only set of load **dynamometers** that physically back-load each real effector so the flight hardware feels representative aero/inertial loads. It covers these effectors: **EPU/propulsion** (STA 1/3/6), **tilt actuators**, and **CSAs** (A2, A4, R1, R3, R4, R6). **Config note:** the ITL is in the **2.1B** configuration, so the **VP (variable-pitch) actuators have NO dynamometers** -- VP dynos existed only in the earlier **2.1A** config. SCITL has no ALS. (JBM08241 §2.1.4, §2.2.8)
- **Loop / IVS split:** the IVS flight sim *computes* the load (msg `CSimulationMegaModelActuatorLoadsMessage`, 100 Hz) from the effector position/speed that the lab feeds back. VeriStand/NI PXIe relays it over UDP to EtherCAT, and remote NI-9145 DAQ chassis run an **FPGA** dyno controller faster than the PXIe (§3.2.6.1). The dyno closes the torque loop on a **load cell** with an integrator-based PID. That local PID runs at ~10 kHz; the IVS outer loop runs at 100 Hz with ~20 ms delay (Owens, ALS ch. 2024-06-28). So the IVS sets *what* load; the ALS dyno *applies* it.
- **Control modes (§2.2.8):**
  - **Propulsion:** the EPU is speed-commanded by the FCCs and its dyno runs in **torque mode**. Some cases swap these (EPU torque / dyno speed); never run both sides in the same mode.
  - The propulsion dyno **must be ON before the EPU enters run**, or the EPU ramps to its 1,200 rpm max.
  - **Tilt/CSA:** the actuator is position-commanded by the FCCs and the dyno has **torque mode only**. Activate the loading dynos only when the actuator is running or the dyno gains = 0, otherwise the dyno drives the actuator into its end stop.
  - Do **not** activate loading in fault-injection cases that stop the actuator. Never "crash" the sim: disarm propulsion, stop actuator loading, then E-stop.
- **Hardware:**
  - EPU dynos use **Unico** drives (480 V 3-ph; the same cabinets host battery 2/4 HV sims). Parameters are set via UEdit, and Unico is the vendor for tuning/runaway issues.
  - Actuator dynos ("combo dyno cabinets") use **Kollmorgen AKD/AKD2G** drives (e.g. RUD-1 blew a fuse and was replaced with an AKD2G, CST-23480). A **Siemens** drive is also listed.
  - Tilt dynos have their own encoder and torque load cell on the DAQ. (In the 2.1A config the VP dyno had a load cell, string pot and external encoder; the 2.1B ITL has no VP dyno.)
  - EPU ALS uses an inertial disk. STA6 has a new stiff coupler plus a 100% inertia disk (Oct 2026).
  - Stack lights on the dynos: green = on but not enabled; amber = enabled, may move; red = HV present.
- **Operator use:**
  - **Startup** (App E): power the Unico cabinets, then the combo dyno cabinets (Main ON, release E-stop). Verify "Dyno green status in System Health" in the VeriStand GUI. The ALS controls (engage/disengage load, gains, encoder reset) live in the VeriStand/ITL Launch GUI.
  - After any E-stop, press each dyno cabinet's green **"Safety On"** button.
  - Per-drive restart sequence (Cheng 2024-10-31): master red button -> interlock reset -> enable request, with the dyno Ebox on.
  - The control station has an **EPU Dyno switch** to kill the EPU dyno (a free-spin to idle is allowed if the dyno's torque loop goes unstable).
  - **E-stop:** all dynos free-spin to stop and HV is disconnected, so the **ALS disengages on E-stop** (also noted by AJ Warwick 2026-12-03).
  - Grafana: "FT-DI - ITL - EPU ALS Integration" (c34294f3...), "Tilt ALS Integration" (ec6c937a...; panel "Dyno Data > Target and Measured Load - Nm"), "Control Surface Actuator ALS + FI" (f5ee0085...). These moved to the LABS-DI folder in Sep 2026 (CST-29973).
- **Encoder reset:**
  - **When to do it (Zoe):** on **lab start-up after the VeriStand deployment**, and any time the **sim and physical hardware setup do not match** (re-zero so dyno encoder and sim agree).
  - The dyno drive has an "encoder option" parameter and a **"reset encoder" bit**: set it high momentarily (Brinton, ALS ch. 2024-02-22). Rashad's procedure (2024-10-31) was to set the gains to 0, toggle encoder reset, then enable the drive.
  - The checklist step "Press EncoderReset under the ALS group" is confirmed correct by Zoe (DM 2026-10-23).
  - Known triggers: the **STA1<->CSA-2 dropout** (Mar 2026; "not test blocking, just annoying and requiring encoder resets"). The CSA A2 dyno encoder read 0 / faulty (2026-03-18). On the tilt encoder, if the rotor arrow passes under the PCB it can cross the threshold and reset position (Zoe 2025-10-03).
- **Current issues are DYNAMIC -- do not memorize specific ones (Zoe):** open dyno/ALS problems change over time. Do NOT commit a fixed list of known failures to memory; instead, when doing data review, actively LOOK for bad signatures (measured load not tracking command, runaway, noise/grounding coupling, excess delay/low bandwidth, ALS backdriving a disabled actuator) and check the live sources (Slack #itl_wp-g_active-loading-system, Jira/CST, Grafana ALS dashboards) for the current state.
- **Validation:** "ALS Validation" = ALS delay and frequency-response capture per effector (CST-23674..23679 under CST-23673). STA6 tilt ALS validation was still incomplete as of 2025-11.
- **NOT confirmed:**
  - Jira and Confluence were not readable this session (no connector), so ticket bodies weren't checked.
  - The exact VeriStand ALS GUI layout and button names beyond "EncoderReset" aren't confirmed.
  - What EncoderReset does internally (zeroing a dyno incremental encoder vs re-homing) isn't documented. Inferred: it re-zeros the dyno drive encoder count.
  - The current tuned gains/bandwidths per station and ALS status on the v3.13+ config aren't confirmed.


## TIMESTAMP REPORTING RULE (Zoe, 2026-12-08, STANDING): REPORT IN PACIFIC TIME
- Every timestamp REPORTED to Zoe, Duke, or the board must be in PT, labelled "PT" or "PST". Raw UTC may stay in my own notes.
- PST = UTC-8 (winter); PDT = UTC-7 (DST, ~mid-Mar to early Nov). Check which applies on the event date.
- HRR/Databricks _pcap_timestamp and _date are UTC: convert before reporting, and mind the date roll. Early-UTC 12-08 events are 12-07 PT.
- main.system_test.command_log is already local PST: do not convert it.
- Example: TR19 tilt-jam trip 00:41:36.374 UTC = 16:41:36.374 PT on 12-07.

## DATA PATH RULE (Zoe, 2026-12-08, STANDING): ITL data = DATABRICKS, NOT GRAFANA
- Pull ALL ITL/lab telemetry from Databricks (main.hrr.*, Statement Execution API, ~/.config/databricks/token.txt).
- Do NOT use Grafana or influx as a data path. Never frame a blocker as "need a Grafana cookie refresh", and never ask Zoe for one.
  Grafana is at most context (window, recorders, panel names).
- If data is missing, state it in Databricks terms: which table, which recorder, what time range, what the query returned.
- Where to look when main.hrr runs short:
  - main.hrr_recorders_info.hrr_recorders_info: recorder registry (assignment, catalog).
  - main.system_test.command_log: lab script log (poe_control, act_reset, ...). Lab names: itl1, scitl1, scitl2, critl. **Timestamps are LOCAL PST.**
  - vehicle_metrics.<hrr-id> schemas: only aircraft/other recorders, no ITL.
  - hrrmonitor* tables: no rows for the ITL HRRs.
- This supersedes the Grafana/influx caveat on the VP daily note above: main.hrr is the source of record.

## DATA-ANSWER RIGOR STANDARD (applies to EVERY data question; added 2026-12-08)
Never state more than the data supports -- a confident WRONG answer is worse than "I don't
know / no data for that". For ANY answer drawn from telemetry, a database, logs, or a dashboard,
ALWAYS do all six:
1. STORE & WINDOW: name the data source(s) and the exact time window queried. Data is often SPLIT
   across stores/namespaces (different DBs, old vs current archives, renamed labs, Databricks vs
   influx). If one store lacks days/rows in the window, CHECK ANOTHER and say so before concluding.
2. DENOMINATOR: state exactly what you counted and over what, and whether excluded states and
   no-data periods are in or out. Give a FRACTION with counts -- never "all day" / "every day" /
   "always" generalized from a subset or across gaps.
3. TIME ZONE / DAY BOUNDARY: state the convention (UTC vs local America/Los_Angeles; mind DST).
   Per-day numbers shift with the boundary; name which you used. Grafana panels display local time.
4. SAMPLE RATE / COUNT: report sample counts; note sparse signals so "fraction of OBSERVED
   samples" is explicit and no-data gaps are understood as excluded, not zero.
5. MEASURED vs INFERRED: separate what you observed from what you assume; give a confidence; NEVER
   interpolate across gaps or present a guess as a fact. If you cannot verify, say so plainly.
6. SIGNAL IDENTITY: confirm the exact measurement/field/tag/column is the signal asked about; a
   dashboard panel plots one specific signal -- verify which before calling it right or wrong
   (e.g. a self-reported BIT/CBIT result is NOT the same as the raw hardware register).

## Data-availability note: ITL VP daily status, 2026-11-24..12-08 UTC (queried 2026-12-08)
- Source: main.hrr.esharedinverterinformationmessage, hrr155a (blue) and 156a (green) agree. Query: VariablePitchControlCoreState plus the 7 VP sensor latches, grouped by _date (UTC).
- ITL VP rows exist on only 5 of 15 days: 11-24, 11-25, 12-03, 12-07, 12-08 (12-08 partial). There are no rows 11-26..12-02 or 12-04..12-06. All 12 lanes report on each of those days.
- Clean days (states only 101/200, 0 latches): 12-03 (mostly 101, ~2M samples at 200) and 12-07 (101 only, never enabled).
- 11-24/25: fault-injection campaign (1003/1004/1008/1090/1092 and latches), as documented in the fault library.
- 12-08: e2/e4/e5 1003+1090, e3 1003, e1B/e3B/e6A 1004, about 324k latched samples. NOT yet investigated (cause unknown).
- The table also holds many other recorders (aircraft and other labs). Fleet-wide scope was not checked.
- CAVEAT (added later the same day): this used main.hrr ONLY. The influx sst archives (Grafana LABS-DI current/old) were NOT checked because the Grafana cookie returned 401. Per the rigor standard, the 'no data' days may exist in influx. The 12-08 faults turned out to be the TR19 test runs (tilt jam 00:41, Batt4 loss 01:30); see the reference case below.

## Reference case: TR19 (v3.13.02) ITL early look -- S4SYSV-3103 TILT JAM e3 + S4SYSV-4005 LOSS OF BATTERY 4 (hrr155a, 2026-12-08 UTC)
Sources: main.hrr equadinvertertelemetrymessage, esharedinverterinformationmessage, eflightcontrollertelemetrymessage (Tilt CRM),
eselectedquadinverterupdatecommandmessage (ShutdownInhibit), eaileron/eruddervatorfeedbackmessage, emissiondisplayactivecrewalertsmessage. All times UTC.
- **Data limits:** 155a and 156a end at 01:34:24.7 UTC on 12-08 (ingest cutoff). The FCC MotorCondition1-6 field (the presumed MAC) is NULL for the whole session, so MAC cannot be checked.
  - DriveMotorTorqueCommandInNewtonMetre is NULL, so torque error cannot be computed. TiltPositionSetPointInRadians reads 0 (not usable).
  - The FCC telemetry signals that ARE usable: CrmErrorCountTilt#, CrmPositionTilt#, TiltCommandResponseMonitorFault#.
  - 93a returned no CAS rows after explode, so it was not usable here.
- **Signal names learned:** Tilt CRM = eflightcontrollertelemetrymessage.CrmErrorCountTilt# (counts +2 per 10 ms frame, trips at ~100) -> TiltCommandResponseMonitorFault# = 1, on all 3 FCC nodes.
  Shutdown inhibit = eselectedquadinverterupdatecommandmessage.{Propulsion,Tilt,VariablePitch}ShutdownInhibit per lane.
### 3103 tilt jam (e3), window 00:36:13-00:43:41
- Enable at 00:36:57. The VP went straight to 200 with NO re-home: the first home was at 00:34:04, so this is consistent with the VP homing rule. Props at 750 rpm. e3 tilt was frozen at 53.7 deg output while being commanded down through conversion.
- CRM error count went 2 -> 94 from 00:41:35.884 to 00:41:36.344 (~0.49 s). FCC TiltCommandResponseMonitorFault3 was set at **00:41:36.374** on FCC 0/1/2. The CRM position at the trip was 43.8 deg vs 53.7 deg actual (~10 deg error).
- e3A/e3B tilt 200 -> **227 at 00:41:36.375/.377**. Hold current +8.51 A on both lanes (same as the 11-24 jam reference); no sensor bits.
- e3 and the **paired station e5** propulsion torque -> 0 within ~1 s (rpm -> ~120). Drive state stays 200, so this is an FCC zero-torque command, not 1003.
  Other stations 750 -> ~995 rpm, later ~1225. **ShutdownInhibit 111 on e1/e2/e4/e6, 000 on e3/e5** from ~00:41:45. VP 200 on all lanes, including e3.
- CAS **Tilt3Fail at 00:41:38.407** (~2 s after the trip). No Tilt3Degd.
- **Separate event at 00:43:08-09 (inside the window, ~30 s before its end):** the HV bus collapsed on 11 of 12 QIs (650 -> 100-330 V). Propulsion went 1003 on e1B/e2/e3/e4/e5/e6B, with e2A 1090.
  CAS Batt1Fail, Propulsion2Fail and Propulsion2-6Degd. QI telemetry stops until 00:50 (bus ~11-14 V, then reboots). Looks like a lab HV drop or teardown; not explained.
### 4005 loss of Battery 4, window 01:26:15-01:41:52 (data only to 01:34:24)
- Enable at 01:27:00 (VP homed 196 -> 200 on e3 only; the others went straight to 200). Props at 750 rpm from 01:27:34.
- Precursor: **SwitchFailG2/G3 01:29:57.96, G1 01:30:01.96** (green-net ESCs), ~45 s before the droop. Same pattern as the 11-25 Batt4 run.
- Bus droop on e1B/e3B/e6A: 645 -> ~583 V (01:30:35) -> ~470 V (01:30:40) -> **1003 at 01:30:42.924/.941/.976 at ~399 V** (criterion: < 450 V). Tilt, VP and pump stay 200/205.
  Peers carry the load. All props go 750 -> ~990 rpm, then ~1100-1225.
- CAS **Batt4Fail 01:30:43.96-01:30:50.99**, then **Batt4Fire from 01:30:51.96** (Batt4Fail drops off the list when Fire appears), Batt4Hot 01:30:55. Propulsion1/3/6Degd 01:30:43.96 for only ~4 s.
- ShutdownInhibit 111 on all 9 unaffected QIs from ~01:31 (000 on e1B/e3B/e6A).
- **Stage 2 at 01:32:03.19-.35:** Tilt, VP and PumpFan on e1B/e3B/e6A -> **1004** at the same instant as a bus EXCURSION to 574-722 V (props ~1100-1170 rpm). The bus then sits at ~417-439 V.
  - **CSA R1, R4 and A4 eActive -> eIdle at 01:32:03.151**, CSI bus -27..761 V. CAS Rudrvator1/4Fail, Aileron4Fail, Tilt1/3/6Degd, Vp1/3/6Degd, EpuCool1/3/6Fault.
  - This REPEATS the 11-25 Batt4/Batt2 stage-2 behaviour. It does not match "Tilt/VP latch UV only < 50 V".
- Pump-fan temperature: FanpumpMotorTemp max 366.7 (e3B) over 01:31:10-01:34:17. Units are not labelled; if Kelvin that is ~94 C (< 125 C).
- **01:34:18: the PEER set also lost (Battery 2 set):** e1A/e3A/e6B -> 1003 at ~386 V, then Batt2Fail and Propulsion1/3/6Fail. A cascade of FCS/inceptor/nav/air-data faults follows at 01:34:22, and recording ends at 01:34:24.
  - **CAUSE (Zoe-confirmed 2026-12-08):** Battery 2 faulted UNEXPECTEDLY at 17:34:18 PT (01:34:18 UTC) -> operators E-STOPPED the lab -> recording ended 17:34:24.7 PT; the tail (to 17:41:52 PT) was NEVER captured and does not exist anywhere. It was not an ingest or Databricks gap. The 17:34:22 PT FCS/nav/inceptor CAS cascade is part of this Batt 2 fault -> E-stop chain, not a second test step.
  - **Verdict read:** the 5-min single-battery cruise criterion was NOT met (~3.6 min, from 17:30:42.9 to 17:34:18 PT) because the run was TERMINATED EARLY by the operator E-stop that the Batt 2 fault triggered. This is NOT a Battery-4 response failure. The Batt-4 response itself (1003 < 450 V, peers carry the load, CAS) matched the criteria. The separate deviation is the stage-2 1004 at 17:32:03 PT.
  - **NEW ANGLE, open:** Batt 2 faulting unexpectedly DURING a Batt-4 test is a potential anomaly in its own right. Candidates, none checked:
    - (a) Overload of the remaining set: ~3.5 min carrying the full load, with props at ~1100-1225 rpm.
    - (b) Damage or stress from the 17:32:03 PT bus excursion (574-722 V).
    - (c) Recurrence: 11-25 also showed Batt4 -> Batt2 stage-2 behaviour.
    - Recommend its own finding. Battery side -> power_network_expert; motor side = peer QI current/power and bus sag in 17:30:43-17:34:18 PT.
- **4005 tail, Databricks search (2026-12-08):** the data is genuinely NOT in Databricks.
  - main.hrr 155a and 156a (all tables checked: quad, shared-inverter, CAS, CSA feedback) end at 01:34:24.7 UTC.
  - The ground recorder 93a CAS also stops at 01:34:24 and resumes at 01:45:15.
  - 1125e/1125f have zero rows on 12-08. No other catalog holds HRR message tables. Other recorders were ingested up to ~19:50 UTC, so this is not an ingest lag.
  - main.system_test.command_log (itl1) shows NO lab command between 17:17:55 and 17:43:08 PST (01:17:55-01:43:08 UTC). The next command is poe_control disable all_lru_boards at 01:43:08 UTC. So the 01:34:24 stop was not commanded.
  - It coincides with the 01:34:22 FCS/nav/inceptor CAS cascade. ~~INFERRED: an ITL-wide network/recorder loss~~ SUPERSEDED: Zoe confirmed it was an operator E-STOP after the unexpected Batt 2 fault (see above). The tail never existed.
  - command_log also shows the 3103 teardown at 16:48:21 PST = 00:48:21 UTC. That is ~5 min AFTER the 00:43:09 HV collapse, so the HV collapse was not commanded either.

## Reference case: TR19 Battery 2 UNEXPECTED fault during S4SYSV-4005 Batt-4 test (ITL 12-07 PT; hrr155a, main.hrr.equadinvertertelemetrymessage). MOTOR-SIDE ONLY.
Context: Batt 4 lost by design at 17:30:42.9 PT. Batt 2 (QIs e1A/e3A/e6B) then faulted at 17:34:18 PT and operators E-stopped the lab (Zoe-confirmed). Times PT, 12-07. Power = MotorTorque x rpm (shaft kW, per motor; the A/B lanes of one motor report the same value). Temps look like Kelvin.
- **GOOD/nominal (pre-17:30:40, 750 rpm):** each Batt-2 lane carries half a motor, ~18-21 kW shaft, phase current 77-92 A, bus 645-648 V. DynamicCurrentLimit is 390 A.
- **Load history on the Batt-2 set:**
  - 17:30:43-17:31:59: carries the whole e1/e3/e6 motors (partners in 1003) at ~990-1000 rpm. Sum ~79-89 kW.
  - **17:32:00: FLEET-WIDE demand step** on ALL stations (e2/e4/e5 too): rpm 1000 -> 1225 and torque ~2.3x. It STARTS ~3 s BEFORE the 17:32:03 stage-2 1004, so it looks like a profile/FCS command, not a reaction (not confirmed).
  - 17:32:20-17:34:17 (~2 min): **~212 kW sustained** (e1A ~75, e3A ~84, e6B ~55 kW). Phase current up to e3A ~245 A and e1A ~220 A, still below DCL 390. Estimated DC draw ~350 A at 638 V (assumed ~95% efficiency). Per lane that is ~2x a healthy-station lane (e2/e4/e5 ~30-42 kW each).
- **Bus voltage = STIFF until the trip:** only ~8-10 V sag (648 -> 638 V) at full load, with NO progressive droop over 2 min. One small blip at 17:34:15 (e1A 633-644 V).
  - Then an ABRUPT collapse at 17:34:17-18: e1A 557 V -> 309-389 V -> ~170 V within ~2 s. The drives went 200 -> 1003 only AFTER the bus collapsed, so the drives are VICTIMS, not the cause. No drive fault before the trip.
- **17:32:03 spike:** 574-722 V was ONLY on the Batt-4 set (e3B 402 -> 698 V). The Batt-2-set bus stayed 641-648 V at 17:32:00-07: NO excursion seen at the Batt-2 QIs.
- **Thermals:** Batt-2 QIs peaked at PCB ~345 K (~72 C) and motor ~336 K (~63 C), cooler than e2A (motor 375 K). No drive thermal limit.
- **11-25 comparison (Batt-4 run, 10:40-10:50 PST):** Batt 2 did NOT fault. Its set peaked at ~117 kW (522 rpm), plus ~149 kW for under 1 min at 1221 rpm, then disarm. The 11-25 Batt-2 loss (19:25 UTC) was a SEPARATE intended test, so this is NOT a repeat pattern.
  - 12-07 put the HIGHEST sustained load yet on the Batt-2 set: ~212 kW for ~2 min, ~1.4-1.8x the 11-25 peak.
- **Assessment:**
  - Overload: SUPPORTED as the leading hypothesis (load/demand-driven trip).
  - Spike stress: NOT supported on the HV bus as seen at the QIs (battery/BMS side not visible).
  - Repeat pattern: RULED OUT as stated.
  - The abrupt, no-sag collapse looks like a discrete disconnect (contactor/BMS/protection or lab-source limit), not depletion or heating sag. INFERRED.
- **Hand to the battery SME (NOT Herbie):**
  - Battery 2 pack/BMS logs at 17:34:15-18 PT: which protection opened (over-current, power, temperature, cell UV, isolation) and its threshold vs ~350 A / ~225 kW.
  - Is the ITL "battery" a real pack or an emulator/lab supply? If a supply, its current/power limit.
  - Was Batt 2 affected by the Batt-4 injection (shared contactor/precharge, switch faults SwitchFailG1-3, the 17:32:03 event)?
  - SOC and temperature at the start of the run.
- **Open motor-side questions:** what commanded the 17:32:00 fleet-wide 1225 rpm step? Expected per test card, or an FCS response? Ask the test team / FCS owner.
- **UPDATE 2026-12-08: the Grafana "bus drop" window from Dizzy collab (epoch 1796693640494-1796693641414 = 12-07 17:34:00.494-01.414 PT) is a PRECURSOR in the SAME TR19 4005 run.** Same mechanism happened 3 times on the Batt-2 set; the 3rd tripped Batt Sim 2 (fast overcurrent, per Zoe).
  - **Ordering (17:34:00, ms PT):** commanded rpm flat at 1225 (FCC PredictedMotorAngularRate1-6) and VP position unchanged.
    1. Pack-4 bus (ebatterypackbusvoltagemessage e4 = the dead pack, held at ~435 V by the windmilling 1004 B/A lanes) starts falling at .730 (435 -> 423 V by .767).
    2. Shafts e1/e3/e6 slow (e6B 1209 rpm at .741, e1B .744, e3A 1189 at .755); the e2/e4/e5 rpm stay flat.
    3. The speed loop on the single live lanes e1A/e3A/e6B surges: torque ~585/645/415 -> 884/891/770 N·m, phase current 217/241/150 -> 329/342/280 A (.78-.85). Est. ~320 kW vs ~212 kW steady.
    4. **Pack-2 bus starts falling at .760** (648 -> 632 at .772 -> ~476 by .90) and sits FLAT at 475-490 V until ~1.11 (CC-fold-like, INFERRED). Inverter DynamicCurrentLimit derates to 241-285 A. Recovery 1.11 -> 1.17 to 649 V.
    - So the pack-2 droop is an EFFECT of the motor load surge, and the surge is a REACTION to the e1/e3/e6 shafts slowing. The trigger of the slowdown is NOT visible motor-side.
  - **Repeats:** a small one at 17:34:15.09 (pack4 429, pack2 638). The TRIP at 17:34:17.88 shows the identical sequence: pack4 418 at .882-.898 first, then e3A 1220 rpm at .853 / 889 N·m 340 A at .957, pack2 sag from .912 -> 439 V at 18.014, then drive current -> 0 (source gone) -> 1003.
    - No other pack-2 dips below 630 V from 17:30:30 to 17:34:17.
  - **Revised Batt-2 hypothesis:** not plain sustained overload. Repeated ~+50% load-surge transients on top of ~212 kW, caused by a common slowdown of the three Batt-4-set shafts; the 3rd surge exceeded Batt Sim 2's fast-OC limit.
    - Candidate triggers (equipment side): something loading the dead Batt-4 bus (which brakes the windmilling windings), or a dyno/load-emulator torque disturbance on stations 1/3/6.
    - Tell them apart with Batt Sim 4 current/state and the dyno torque on stations 1/3/6 at 17:34:00.70-.75 PT.
- **RECONCILED with Dizzy 2026-12-08: candidate (b), the dyno/sim side, is the leading chain (pending Dizzy's sign/clock checks).**
  - **Chain:** the TDMS sim "Speed Command" (the dyno side, NOT the FCS) stalls from 00.600 to .794, then catches up in a burst that steps it 1225.8 -> 1152 rpm (.816 TDMS). The dynos on stations 1/3 brake (650 -> 1500 / 600 -> 1443 N·m), the shafts slow, and the single live drive lanes e1A/e3A/e6B fight to hold the FCS 1225 rpm (~890 N·m, ~340 A). Batt Sim 2 then holds at its current limit (BCDM2 ~560 A, bus ~475-490 V) and recovers.
  - **Clock:** recovery is the only usable anchor. TDMS bus recovery ~01.28 vs hrr pack-2 back to 649 V at 01.173-.207 gives TDMS ~ hrr + ~90 ms (+/-20). On the hrr clock the dyno step then lands at ~.726, which coincides with the pack-4/shaft slowdown onset (.717-.730). Timing alone is marginal.
  - **Discriminators:** (1) the dyno torque SIGN: more braking supports (b); the dyno adding drive torque supports (a). (2) Whether the step hit dynos 1/3/6 only: e2/e4/e5 showed no rpm dip and no current rise. (3) Whether the TDMS command also stalled and stepped at 17:34:15.0 and 17:34:17.8 (the trip).

## Reference case (round 1, motor side): STA1 string-pot "fluctuation" 16:48:30-45 PT 2026-12-09, ITL (joint with Dizzy)
Sources: main.hrr hrr-0000155a, e1A/e1B. equadinvertertelemetrymessage (VariablePitchAngleOutputResolver [rad], VariablePitchMotorTorqueCurrentIq, VariablePitchMotorSpeedInRpm, VariablePitchDriveState); esharedinverterinformationmessage (VariablePitchCalibratedOutputEncoderInRadians, VariablePitchTorqueSetPoint, VariablePitchIqActual, VariablePitchControlCoreState, VariablePitchJamDetected); eflightcontrollertelemetrymessage (CrmPositionPropeller1 = FCC VP reference-model position, CrmErrorCountPropeller1, PredictedMotorAngularRate1).
- **Signal notes:** VariablePitchPositionSetPointInRadians reads 0 again (unusable). Use FCC CrmPositionPropeller1 as the commanded-VP proxy. VariablePitchCalibratedMonitorPositionSensorInRadians is NULL.
- **Down-swing:** drive encoder 59 deg (1.03 rad) -> ~5 deg by 16:48:30. It tracked the CRM throughout: fast phase 16:48:07-14 at -600 rpm, then a slow ramp. Iq steady at -1.0 to -1.4 A, VP drive state 200, no jam, CRM error 0.
- **In the "fluctuation" window, the drive saw REAL, COMMANDED moves (CRM moves first or together, CRM error 0):**
  - 16:48:31.0-32.0: 5.2 -> -4.3 deg (CRM -> -5.0 deg, the min-pitch limit).
  - 16:48:32-36: holds at -4.2/-4.4 deg, velocity 0, Iq ~-0.5 A. No hunting or limit cycle.
  - 16:48:36.0-36.75: up to +5.8 deg (CRM +4.3 deg).
  - 16:48:37-40: back down to -4.2 deg.
  - Prop speed swings with the pitch moves (990 -> 750 -> 1006 -> 810 rpm). The FCC speed command ramped 990 -> 1113 from 16:48:34.
- **Floor:** both approaches stop at -4.2..-4.4 deg against a -5.0 deg command, with low hold current. A possible soft/mechanical low-pitch stop or calibration offset; INFERRED.
- **End:** HV collapse at 16:48:40.5-41 (e1A 597 V, e1B 191 V, prop 238 rpm). QI telemetry ENDS 16:48:40.5/41.0, just before the string-pot 72.000 clamp at ~16:48:42. So after ~16:48:41 there is no drive data and the drive was likely unpowered; the clamp is not drive motion.
- **Side note:** e1B propulsion was 1003 with its bus at ~240-375 V for the whole window (its HV side unpowered / windmill-held). VP on e1B stayed 200.
- **Round 2 (2026-12-10) with Dizzy's 1 kHz CSV (lab_equipment_expert/exports/sta1_fluct_1648.csv):**
  - **Clock:** tdms = hrr + 0.108 s, from STA3 string pot vs e3A VariablePitchCalibratedOutputEncoderInRadians over 16:48:25-40.3 (sharp minimum, rms 0.25 deg, gain 0.93). The STA1 smooth ramp alone gives +0.13 s but is too flat to pin.
  - **Map:** string-pot deg ~ 0.95 x drive encoder deg + 1.1 (rms 0.32 deg pre-event).
  - **Gotcha:** the tdms column sta1_vp_position_rad is the SAME signal as the string pot (in rad), not drive data. If any lab loop consumes it, it saw the fault.
  - **Overlay 16:48:31.117-40.4 tdms:** real motion -3.6..+7.4 deg (string-pot scale), max rate 46 deg/s. String pot -7..+53 deg. Real motion explains ~3% of the variance; only 22% of samples are within 3 deg of real.
    - Excursions are ONE-SIDED: 6,777 samples above real vs 49 below. The lower envelope (p5/p10 of the residual = -1.1/-0.4 deg) sits ON the real position. So the sensor reads true when "connected" and jumps high when not.
    - The fault rate is not position-dependent within the bottom band (72% at >= 3 deg, 57% at 0-3, 76% below 0).
  - **Timing:** onset 31.117 tdms = 31.01 hrr, the start of the fastest commanded down-move (within ~0.1 s). 6_AI2 went wild at 30.397 tdms = 30.29 hrr, when the drive was quiet (slow ramp, Iq -1.3 A, no event).
    - STA3 and STA6 string pots ALSO go to the 72.000 clamp at ~16:48:41.5-42 tdms, so the clamp is LAB-WIDE. It comes ~0.8-1.3 s after the HV collapse (40.5-41 hrr = 40.6-41.1 tdms).
    - The STA1 load-cell negative shift starts ~40.0 tdms = 39.9 hrr, ~0.6 s BEFORE the HV collapse. It coincides with the VP settling at its -4.2 deg floor (39.75-40.0 hrr). INFERRED.
  - **Converged read:** an STA1 sensor-circuit fault shared by 6_AI0 and 6_AI2 (common cable/connector/excitation/module on STA1 NI-9145 slave 0). It is open-wiper / floating-input-like (one-sided), possibly aggravated by VP motion. NOT actuator motion and NOT drive interference.
    - Why not the drive: no drive event at the 6_AI2 onset; STA3/STA6 drives made the same moves cleanly; broadband spectrum with no PWM line.
    - The end of the fault and the 72.000 clamp = a lab-wide power-down/E-stop after the HV collapse (sensor excitation lost). INFERRED.
  - **6_AI2 identity: UNKNOWN to me.** It tracked 6_AI0 ~2.5 deg lower pre-event, so INFERRED to be a second position sensor on the STA1 VP. It is not a drive channel; drive feedback is digital on the network, not on the NI DAQ.
- **Round 3 (2026-12-10): broken RVIT found on STA1 (only STA1 has one), so 6_AI2 = RVIT very likely. EPU1 envelope check (hrr e1A PropulsionPhaseCurrent; tdms = hrr + 0.108 s):**
  - **Context:** e1A was STA1's ONLY live propulsion lane (e1B in 1003, bus ~340 V).
  - **Onset:** 75-77 A until 31.061 hrr, then 293 A at 31.158, then **pegged 349-358 A / 900 N·m** (the torque limit) from 31.258. rpm sags 990 -> 740-930 against an FCC command of 990-1113. The EPU was being overpowered by Dizzy's STA1 dyno surge.
    - The string-pot fault onset (31.117 tdms = 31.009 hrr) LEADS the current rise by ~50-150 ms.
    - 6_AI2 went bad at 30.29 hrr with the EPU steady at 75 A.
  - **Dip:** current falls to 18-103 A at 36.26-36.66 hrr (36.37-36.77 tdms). The string pot is CLEAN at 36.1-36.6 tdms, again leading by ~0.1-0.2 s.
  - **End:** 351 A at 40.358 hrr, then 5 A / 421 V at 40.459 hrr = **40.567 tdms vs fault end 40.545 tdms (~20 ms match)**.
  - **Control:** STA3 e3A stayed at 30-66 A. STA1 was the only station with a lane at its current limit.
  - **Read:** two-factor.
    - Susceptibility = STA1-specific (broken RVIT on the shared module and/or STA1 shield/ground).
    - Aggressor = STA1 high-power drivetrain: the envelope matches well (the end to ~20 ms, the dip, the STA1-only pegging), but the onset leads the EPU current, so the EPU is not the onset trigger.
    - The dyno drive/torque surge (which leads the EPU response) fits the onset better. Needs Dizzy's dyno torque at ms resolution.
    - Broadband spectrum does NOT exclude PWM: 1 kHz sampling with no anti-alias filter (NI-9205) aliases switching noise into broadband.
- **CONVERGED ROOT CAUSE (FINAL) -- STA1 string-pot fluctuation 2026-12-09 16:48:31.1-40.5 PT (ITL-Marina). Zoe-approved closure 2026-12-10, joint with Dizzy.**
  - **A MEASUREMENT fault, NOT actuator motion.** The VP was healthy: drive state 200, no jam, VP Iq -1.0 to -1.4 A. Real commanded VP motion was ~+/-10 deg, explaining ~3% of the string-pot signal.
  - **UNIFIED (Zoe 2026-12-10): SINGLE PRIME CAUSE = the broken STA1 RVIT.** Chain: RVIT break 16:48:30.397 tdms -> its corrupted blade-pitch feedback runs away the STA1 dyno/sim aero-load command -> STA1 dyno torque surge overpowers EPU1 (e1A pegged ~350 A / 900 N·m, losing speed) -> common-mode current lifts the RVIT-compromised string-pot reference -> one-sided string-pot railing. The dyno-surge mechanism is INFERRED (Zoe), consistent with timing: break 30.4, surge 31.27-31.37 tdms. Only STA1 has an RVIT, so only STA1 surged; STA3/STA6 stayed at 100-300 N·m. The drive transient below is a CONSEQUENCE of the RVIT break, NOT an independent cause.
  - **Initiating cause:** the broken STA1 RVIT harness (stand channel 6_AI2; only STA1 has an RVIT, physically found broken). It failed first at 16:48:30.4 tdms, before any VP motion or torque change, compromising STA1's sensor ground/reference path.
  - **Downstream trigger (was "necessary trigger"; now known to be caused by the RVIT break):** an STA1-only high-current drive transient, 16:48:31-40.5.
    - EPU1 (e1A, STA1's only live lane) was pegged at ~350 A / 900 N·m, overpowered by an STA1 dyno torque surge.
    - The fault leads the EPU current by ~50-150 ms at onset, but tracks it through the 36.3-36.8 dip and ends within ~20 ms of the HV collapse.
    - Mechanism (converged, INFERRED): common-mode current from the drivetrain lifted the compromised string-pot reference, giving one-sided HIGH errors.
  - **Why only STA1:** STA3/STA6 had the same HV but no RVIT, hence no dyno surge and light torque, and stayed clean.
  - **Clock:** tdms = hrr + 0.108 s.
  - **72.000 deg clamp:** the converged write-up calls it a separate real VP move past the top of the string-pot scale.
    - **MY CAVEAT (unresolved, not blocking closure):** in Dizzy's CSV, STA3 and STA6 ALSO go to 72.000 at ~16:48:41.5-42. STA1 drive telemetry ends 16:48:40.5 at the HV collapse, so I could not confirm a real STA1 move.
    - If revisited, check whether all three VPs really moved up together (lab-wide), rather than clipping.
  - **RESOLVED 2026-12-10 (Zoe), formerly OPEN:** "why STA1 alone saw the dyno torque surge" is explained by the RVIT break above. SUPERSEDED: my speculative link to the 12-07 dyno speed-command step (BattSim2/TR19 trip) does NOT hold for this event (RVIT, not a commanded dyno step). The 12-07 step stays under the Battery 2 / BattSim2 case, which is now Dizzy's; it is de-linked from this event.

## REFERENCE CASE -- Batt-4-OUT HIGH-TEMP: 12-09 vs 08-25 passing baseline (ITL, motor side; 2026-12-10)
Sources: hrr-0000155a (blue) equadinvertertelemetrymessage / eflightcontrollertelemetrymessage / emissiondisplayactivecrewalertsmessage;
main.tdms.epus joined to properties_file location 'ITL-Marina'. Temps in telemetry are K (subtract 273.15). The window spans pulled:
Aug 25 PDT 23:34-23:47Z; Dec 9 PST 2026-12-10 00:15-00:47Z. The build label is BLANK in both (tdms product_sw_release/test_software_version
are empty; specimen_id is 'Mini-ITL-debug' on Aug and 'ITL' on Dec).
- **Profile differs, so align by phase.**
  - Aug (BASELINE): run 16:36:21 -> 469/718/550 rpm -> Batt-4 loss at 16:39:00 (2.6 min in) -> 275 rpm hold 16:40-16:44 -> ramp -> shutdown 16:46:22-16:46:42.
  - Dec: run 16:15:50 -> 25 min heat-soak (five 525 rpm / ~60 deg-pitch high-load segments, ~1650-1700 Nm per station, ~300 A per QI) -> Batt-4 loss at 16:41:27 -> 302-305 rpm hold 16:42-16:47+.
- **Batt-4 loss signature is IDENTICAL in both (GOOD reference):**
  - SwitchFailG1-3 ~10 s before.
  - e1B/e3B/e6A go 200 -> 1003 within 0.1 s; their bus falls to ~255-262 V.
  - The partners e1A/e3A/e6B hold 645-648 V (minimum live bus 634 V Aug vs 637 V Dec).
  - Propulsion1/3/6Degd for ~4 s, then Batt4Fail and Batt4Fire.
  - Speed tracks the FCC command within ~1% throughout. CRM error counts are 0. No 1004 or jam during the run.
- **Comparable post-drop hold, Aug vs Dec, per surviving QI:**
  - Speed: 275 vs 304 rpm. CRM VP: 57 vs 58.5 deg.
  - Torque: 440 vs 590 Nm (+34%); dyno 432 vs 600 Nm (it matches the EPU in both).
  - Current: 157 vs 220 A (DCL 380-390, so 41% vs 58% of the limit).
  - Coolant: 59 vs 68 C. Motor: 66 vs 78 C. SiC: 83 vs 112 C. All are falling in both runs.
  - Kt is 2.8 vs 2.7 Nm/A (consistent with a hotter magnet).
- **Thermal (BAD vs baseline):**
  - Peaks on the real stations, Aug vs Dec: coolant 73 vs 108 C, motor 79 vs 125 C, SiC 95 vs 147 C, DC caps 74 vs 99 C, VP inverter 77 vs 99 C.
  - Dec raised Epu1/3/6Hot from 16:19 (Aug only raised Hot after the drop, at 16:39+).
  - Dec raised **Epu1Overtemp 16:20:06-16:21:44 and Epu3Overtemp 16:20:13-16:21:30 on the REAL stations**; Aug had no Overtemp.
  - Inferred thresholds: Hot is about coolant 70-80 C; Overtemp sets at about coolant 95 C / motor 105 C / SiC 125 C and clears at about coolant 82 C.
  - DynamicCurrentLimit stayed at 380-390 (no current derate) and there was no trip.
  - The emulated e2/e4/e5 latched Overtemp (sim SiC up to ~225 C, model only).
  - ThrustLimitWarning fired on all 6 stations at 16:29 and 16:36 (Dec only).
- **Dyno:**
  - Dec transducers clip at ~2150 Nm in brief spikes (<=0.14% of samples, 16:22-16:40); the Aug peak was 1853 Nm.
  - The Dec hold has short torque spikes on ALL three stations (16:43 and 16:46; EPU peaks 295-318 A); the Aug hold maximum was 557 Nm.
  - These are not STA1-specific, so there is no STA1 precursor before 16:47.
- **Verdict:** electrically and controls-wise consistent with the passing baseline. It is NOT thermally equivalent: Dec was a much hotter, higher-load run with real-station Overtemp before the drop.
  - Whether it "passes" depends on the test's thermal criteria, which I don't have.

## REFERENCE CASE -- STA3 VP homing TIMEOUT x3 (ITL 2026-12-09 17:13-17:22 PT; early look 2026-12-10)
Sources: hrr-0000155a equadinvertertelemetrymessage + esharedinverterinformationmessage; tdms all_groups 'Variable Pitch' 6_AI0 / '6_AI0 2' / '6_AI0 3' (ITL-Marina).
- **What failed:** STA3 VP only (tilt homed fine; tilt went straight to 200). Both lanes e3A and e3B go 196 -> **1051 after exactly 8.0 s**, which is the homing TIMEOUT.
  - Attempts: 17:13:29.7, 17:19:28.7 and 17:22:04.8. Power cycles (0/91/95/101) at 17:18:08 and 17:20:50 between attempts.
  - It never reaches 197.
- **BAD signature:**
  - e3A (the A lane does the homing; the B lane is passive with Iq 0 on every station) holds Iq at **-2.5 A = the homing current cap for the full 8 s**.
  - There is **zero motion**: VP motor speed is <=2 rpm, the input-resolver span is 0.00 deg, and the stand string pot '6_AI0 2' is pinned at 72.000 deg.
  - The e3A VP motor warms ~2 C per attempt (current really flows). No jam flag is raised.
- **GOOD comparison (same instants):**
  - e1A/e6A also start at -2.5 A but break away within ~0.3 s.
  - Their string pots dip off 72 to ~70-71 deg during back-off, and they finish 196->197->198->200 in ~2.4-3.7 s (normal timing).
  - At the 3rd enable STA6 did not re-home because there was no reset; that is consistent with the homing rule.
- **Context:**
  - The last good STA3 home was **16:15:16.9** (normal, 2.3 s), and STA3 VP then moved normally to ~1 deg.
  - At the **16:48:40-42 HV collapse**, all three VPs went uncommanded to the **+72 deg physical max-pitch stop** (gas spring) and stayed there until 17:13.
  - STA1/STA6 pull off that stop at 2.5 A; STA3 can't.
- **Root cause (INFERRED, early look):** the STA3 VP actuator is mechanically stuck or high-friction at the +72 deg hard stop after the uncontrolled gas-spring drive to the stop. Breakaway exceeds the 2.5 A homing cap, so every attempt times out.
  - This fits STA3's known VP mechanical/gas-spring issue (2026-11-24 degenerate home with resistance on back-off; IR-1226).
  - Alternative not excluded: the VP motor makes no torque despite current (commutation/phase fault).
  - No link to the STA1 RVIT itself; the common factor is the 16:48 HV collapse driving all VPs to the stop.
- **Next checks:**
  - Power off and try to move the STA3 pitch plate off the +72 stop by hand (bind vs free).
  - Inspect the ball screw end-of-travel and the gas spring.
  - If it moves freely, check the e3A VP commutation/phase currents.
- **VP-current check of the +72 deg arrival (2026-12-11; SUPERSEDED by the peak-phase note below -- the Iq field is NOT what panel 568 plots):** VP actuator Iq = main.hrr.esharedinverterinformationmessage.VariablePitchIqActual (~1 kHz). The same values appear in equadinvertertelemetrymessage.VariablePitchMotorTorqueCurrentIq at 10 Hz.
  - Units: A, inferred from the field name and the -2.5 A homing cap; not schema-confirmed.
  - Sign, validated: NEGATIVE = pitch-decreasing torque (against the gas spring). Disarmed (101) reads 0.00.
  - TDMS has NO VP-drive-current channel. 'Currents' AI8x_*_QI* = QI propulsion; 1_Load_* = the VP load rig.
  - The HRR (155a/156a) ENDS at 16:48:41.03 / 40.97 PT and resumes at 17:06:31; 1125e has no rows. So there is NO VP current for the 16:48:41.3-42.1 rise to +72.
  - Up to 41.03, all three VPs were in state 200 holding small negative current (<=1.7 A). There was no drive-into-stop current on STA3.
  - The HV bus collapses from 16:48:40.4 (647 -> 253 V by 40.9). All three string pots start rising together at ~41.3 tdms, i.e. after HV loss, at similar rates. STA3 starts highest (6.9 deg vs -0.2/5.5), so it arrives first.
  - Read: the rise looks like a gas-spring drift, not a powered crash; impact current is unobservable. Panel 568's source is unconfirmed (no Grafana access).
- **CORRECTED 2026-12-11 (Zoe): panel 568 "VP inverter peak phase current" = main.hrr.einvertermotorstatemessage.PeakPhaseCurrent WHERE EControllableElement='eVariablePitchServo'** (~100 Hz per lane on 155a/156a; amps labeled).
  - Validated:
    - Disarmed it reads 0.03 A.
    - During the e3A homing stall it reads 2.50 A, matching the -2.5 A Iq cap.
    - During the healthy STA6 60->8 deg move it reads 0.6-0.8 A.
    - It tracks |PeakMotorTorqueCurrentIq| with Id ~0.
  - DATA EXTENT: it ends at 16:48:41.02 (155a) / 40.97 (156a), and e1A/e6A at 40.47. There is no ITL row 41.1-46.1, and 1125e has none.
    - Only other rigs (SC-ITL-2 306a/307a reading 0.0, WhirlyBird 139a, VPA Dyno, Prop Balance Stand) run to 46 s. Any 41-46 s trace on the panel is not ITL-Marina data.
  - Peaks 36.5-41.02: STA3 e3A/e3B 1.54/1.55 A at 40.55 (bus ~387 V, collapsing; VP motor speed about -630 rpm, not stalled); STA6 e6B 3.41 A at 40.55; STA1 e1B 2.06 A at 41.02 (rpm 0).
  - During the bus collapse (40.4-41.0), the e3 and e6B VP motors spin to about 1000-1400 rpm with ~1-2 A: back-driven, likely the start of the gas-spring rise.
  - **No distinct STA3 high-current stall.** The 42.0 stop arrival is after the data ends, so a powered crash can be neither confirmed nor excluded from current.
- **Side flag (unverified):** the first-attempt A-lane 196-phase was short on e6A (1.1 s) and e1A (1.5 s) vs the ~2.4 s reference. Possibly degenerate homes; worth checking the offsets.
