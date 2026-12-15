# Starting, Stopping and Protection

Merged from Petruzella, Electric Motors and Control Systems (EM) and Herman, Industrial Motor Control 7th ed. (IMC). Tags are (book, chapter/section, page). NEC numbers/values come from older editions (IMC explicitly NEC 2011; EM edition not stated, treat as older) - verify against the current NEC/AHJ before design use. Items marked "(inferred, not in book)" are not stated by either book.

## Contactors and magnetic/manual starters
- Contactor: contacts operate when coil energized; rated for loads over 15 A; 2/3/4 pole; no overload protection. Starter = contactor + overload relay, rated in hp; poles counted on load contacts only. (EM Ch6 Pt1, p.135-138; IMC Ch5 'Motor Starters', p.67-68)
- Auxiliary contacts are much lower rated (about 1-10 A), used for interlock/hold-in/indication; adding aux blocks can replace control relays used only for interlock logic. (EM Ch6 Pt1, p.135-138; IMC Ch5, p.52, 69-72)
- Magnetic starter = main contacts + holding (aux) contact + coil + OL relays; OL NC contact in series with coil. Factory wiring: OL contact to coil, coil to holding contact, L2 to OL contact (remove L2 jumper if a control transformer is used). (EM Ch2 Pt5, p.37; EM Ch6 Pt3, p.150)
- Manual starter: mechanically moves all contacts with 3 thermal OL devices that trip it; trip leaves lever in center; wait about 2 min for heater to cool; used for drill presses/saws; 3-pole types for <=10 hp infrequent starts. (EM Ch2 Pt5, p.37; EM Ch8 Pt2, p.188-189; IMC Ch3, p.27-32)
- Fractional-hp manual starter (toggle) = switch + OL heater; 1 hp or less is "fractional"; one pole for 120 V, 240 V motors need two load contacts (NEC: disconnect opens all ungrounded conductors); across-the-line only. (IMC Ch3, p.27-28; EM Ch4 Pt2, p.68-69)
- Manual push-button starters: 2 or 3 load contacts; up to 5 hp 1-ph, 2 hp DC, 10 hp 3-ph; after trip let heaters cool then press STOP harder to reset. (IMC Ch3, p.31-32)
- Manual starters have no low-voltage release behavior: restart automatically on power return - OK for unattended pumps/fans/HVAC, hazardous for lathes, saws, mills, drill presses. Magnetic starters give remote/automatic control and low-voltage protection. (EM Ch8 Pt2, p.188-189; IMC Ch3, p.28)
- Combination starter = disconnect + fuses/breaker + starter (+ control transformer, pushbuttons) in one enclosure; door interlock. (EM Ch8 Pt2, p.189-190; IMC Ch1, p.4)
- MCC: modular plug-in combination starters (also soft starters, VFDs, PLCs, feeder breakers) on a common bus; removable terminal strips allow quick swap. MCC fault energy is very high (arc-fault lethal at 30 ft est.): stand to the side, arc-rated PPE. (EM Ch3 Pt1, p.47-48; IMC Ch5, p.70; IMC Ch49, p.420-421)
- Primary control device (contactor/starter) switches the load; pilot devices (switches/relay contacts) drive it and must not switch hp loads unless rated. Pilot devices that control a motor directly need line-voltage contacts (15-20 A) vs pilot-duty (1-3 A) for starter coils. (EM Ch4 Pt1, p.60-61; IMC Ch3, p.30)
- Electrically held contactors need continuous coil power; mechanically held (latched) need only a pulse (quieter/cooler; lighting) with latch/unlatch coils and coil-clearing contacts so momentary-rated coils do not burn out. Use only where restart after power loss is safe. (EM Ch6 Pt1, p.138-139; IMC Ch5, p.65-66)
- Mercury relays: contacts self-renew, must mount vertically, toxic. (IMC Ch5, p.66-67)

## Two-wire vs three-wire control, low-voltage release/protection
- Two-wire: maintained pilot device (thermostat, pressure/float switch) in series with coil; low-voltage release (auto restart on power return), NOT low-voltage protection; use only where unexpected restart is safe (sump pumps, refrigeration compressors); can control 3-phase motors. (EM Ch2 Pt5, p.37-38; EM Ch6 Pt1, p.137; IMC Ch18, p.162-163)
- Three-wire: momentary start/stop with NO seal-in (holding) contact in parallel with START and NC STOP in series; low-voltage protection (manual restart after power loss); used far more than two-wire. (EM Ch2 Pt5, p.38; EM Ch8 Pt2, p.189-190; IMC Ch18, p.165-166)
- Multiple START buttons in parallel; multiple STOP buttons in series (NC). Stops in parallel would not stop until all pressed. (EM Ch2 Pt1, p.18; EM Ch8 Pt2, p.189-190; IMC Ch28, p.206, 212)
- Definitions: low-voltage release (solenoid across line; restarts automatically on voltage return) vs low-voltage protection (manual reset after power returns). Glossary: LVP = magnetic 3-wire manual restart; LVR = 2-wire automatic restart. (IMC Ch3, p.32-33; IMC Glossary, p.551-554)
- Troubleshooting a 3-wire starter that will not pull in: stop button, OL contact, start button, coil, control fuse/transformer, line voltage; holding-contact failure causes drop-out when START released. (EM Ch2 Pt5, p.38-39)
- Overload relay contact is isolated from the heater, so it may be on a different voltage than the motor. (IMC Ch52, p.448)
- Logic/PLC caution: after an OL trip/reset, the circuit must not auto-restart. Use the field-wired starter aux contact (M1) as seal-in; wire stop buttons NC (programmed XIC); in solid-state logic put STOP and OL in series with the latch input. (EM Ch10 Pt4, p.266-267; IMC Ch52, p.446-450)
- Overload relay with two contacts: NC in the starter coil circuit (hardwired trip) + NO to PLC input for annunciation; use interposing relays so two power sources never meet. (IMC Ch4, p.47-49; IMC Ch54, p.466; IMC Ch53, p.459-460)

## Control power, control transformers, control-circuit rules
- Control voltage typically 120 V from a step-down control transformer (12/24/120 V used); lower voltage is safer and a control short trips OCPD quickly; coil voltage must match. Line-voltage control (no transformer) coil voltages: 24, 120, 208, 240, 277, 480, 560. (EM Ch2 Pt1, p.17; EM Ch3 Pt3, p.53-55; EM Ch6 Pt1, p.137; IMC Ch6, p.76; IMC Ch18, p.164)
- Control transformer secondary must be grounded on the coil-common (L2) side, with fused/switched hot leg: a ground fault then blows the fuse; grounded on the L1/switched side, a ground fault energizes the coil and defeats stop. NEC: control transformer inside controller connects on load side of disconnect; control circuit must be disconnected with the disconnect (430.74). (EM Ch2 Pt1, p.20; EM Ch3 Pt3, p.54; EM Ch8 Pt1, p.185-186)
- Dual-primary control transformer (H1-H4, 2x240 V): series (link H2-H3) for 480 V = 4:1; parallel (H1-H3, H2-H4) for 240 V = 2:1; wrong linking gives wrong control voltage. Multi-tap versions for 480/277/240/208. (EM Ch3 Pt3, p.53-55; IMC Ch6, p.76-78)
- Rated in VA; typical 75-1000 VA; single starter 75-100 VA; max secondary current = VA / V (250 VA at 120 V = 2.08 A). (IMC Ch6 'Power Rating', p.78-79)
- Fusing per NEC 430.72(C): primary under 2 A up to 500% of rated primary current; alt per 450.3(B) 300%; secondary 167% (secondary under 9 A). Round to standard size (240.6): 300 VA at 240 V -> 6 A primary; secondary 2.5 A x 1.67 -> 3 A. Protect per NEC 430.72. (EM Ch3 Pt3, p.53-55; IMC Ch6, p.80-82) [older NEC edition]
- Floating (ungrounded) control: meter-to-ground readings are meaningless (ghost); put a probe directly on one transformer side. (IMC Ch6, p.79-82)
- Control power setup: 480 V -> 120 V control transformer with fused control wiring and manual ON-OFF disconnect. (IMC Ch48, p.408)

## NEMA vs IEC starter/contactor ratings
- NEMA AC contactor sizes (A per main contact, 600 V max): 00=9, 0=18, 1=27, 2=45, 3=90, 4=135, 5=270, 6=540, 7=810, 8=1215, 9=2250. DC: 1=25, 2=50, 3=100, 4=150, 5=300, 6=600, 7=900, 8=1350, 9=2500. Between sizes choose larger (80 A -> size 3). (EM Ch6 Pt2 Fig 6-21, Ex 6-1, p.145-146)
- NEMA ratings are 8-hour open ratings (copper contacts need operation at least once per 8 h; equal continuous for silver); conservatively built with reserve capacity, interchangeable. (EM Ch6 Pt2, p.145)
- NEMA starter max hp, 3-ph, non-plugging/non-jogging (230 V / 460 V): 00: 1.5/2; 0: 3/5; 1: 7.5/10; 2: 15/25; 3: 30/50; 4: 50/100; 5: 100/200; 6: 200/400; 7: 300/600; 8: 450/900. 208 V motors use the 200 V rows. Size 00 = 2 hp and size 8 = 900 hp at 460 V. (IMC Ch5 Fig 5-39, p.69; IMC Ch47 Figs 47-34/35, pp.398-400)
- NEMA 1-phase hp (115 V / 230 V): 00: 1/2 / 1; 0: 1 / 2; 1: 2 / 3; 2: 3 / 7.5; 3: 7.5 / 15. (IMC Ch5 Fig 5-39, p.69)
- NEMA table is for non-plugging, non-jogging duty; plugging/jogging requires derating (next larger reversing starter if plugging/reversing more than 5 times/min). (IMC Ch5 Fig 5-39, p.69; EM Ch8 Pt4, p.204-205)
- IEC contactors are 30-70% smaller than NEMA and rated by utilization category rather than standard size; IEC contacts are physically much smaller, so common practice is to up-size IEC starters one or two sizes. (EM Ch6 Pt2, p.146; IMC Ch5, p.68-69; IMC Ch47, pp.398-400)
- IEC sizes A-Z rated by max amps (A 7, B 10, C 12, D 18, E 25, F 32, G 37, H 44, J 60, K 73, L 85, M 105, N 140, P 170, R 200, S 300, T 420, U 520, V 550, W 700, X 810, Z 1215 A); 3-ph hp at 460 V: A 3, B 5, C 7.5, D 10, E 15, F 20, G 25, H 30, J 40, K 50, L 60, M 75, N 100, P 125, R 150, S 200, T 250, U 350, V 400, W 500, X 600, Z 900. (IMC Ch5 Fig 5-42, p.71)
- Sizing examples: 60 hp 480 V -> NEMA 4 / IEC L; 100 hp sync 480 V -> NEMA 4 / IEC N; 20 hp 480 V -> NEMA 2 / IEC F; 150 hp 440 V -> NEMA 5 / IEC R. (IMC Ch47, p.403-405, 398-401)
- IEC AC categories: AC-1 non/slightly inductive (PF >= 0.95); AC-3 squirrel-cage, break while running (inrush 5-8x In); AC-4 starting/plugging/inching (makes and breaks 5-8x In at up to full voltage). IEC DC: DC-1 L/R <= 1 ms; DC-2 break running shunt motors (~2.5x); DC-3 shunt inching/plugging L/R <= 2 ms; DC-5 series inching/plugging L/R <= 7.5 ms. (EM Ch6 Pt2, p.146-147)
- IEC terminal markings: coil A1/A2; power 1/3/5 to 2/4/6; aux 13-14, 21-22. (EM Ch6 Pt2 Fig 6-22, p.146)
- NEMA and IEC largely interchangeable in ratings; NEMA starters tend to be larger/more conservative. (EM Ch1 Pt2, p.12)
- Load types for contactor selection: tungsten lamps (hot:cold ~10:1), resistive heaters, inductive (current lags), capacitive PF caps (current leads). (EM Ch6 Pt2, p.146)
- Starter contacts shrink as voltage rises (current halves for same power). (IMC Ch5, p.67)
- AC starter substituted for DC starter of the same V/A rating is inadequate (arc suppression). (EM Ch8, p.209)

## Enclosures
- NEMA types: 1 general purpose; 3 outdoor dust/rain/ice; 3R rain/ice; 4 washdown watertight; 4X plus corrosion; 6/6P submersion; 7 Class I hazardous gas (explosion-proof); 9 Class II dust; 12 indoor dust/drip; 13 dust/oil/coolant. (EM Ch4 Pt1, p.62; EM Ch6 Pt2, p.147; IMC Ch1, p.3-4; IMC Ch3, p.29)
- NEMA-to-IEC IP guide: 1=IP10, 2=IP11, 3=IP54, 3R=IP14, 3S=IP54, 4/4X=IP56, 5=IP52, 6/6P=IP67, 12/12K=IP52, 13=IP54. Do not use in reverse (IEC lacks corrosion/oil/ice tests). (EM Ch6 Pt2, p.147-148)
- VFD/drive enclosures: NEMA type suited to environment; avoid dust, wet, corrosion, vibration, sun; ventilate; working space per NEC Art. 110. (EM Ch10 Pt2, p.245)

## Contactor coils, contacts and arc suppression
- Coil operating limits 85-110% of rated voltage (NEMA); keep within +/-5% to minimize contact wear. Overvoltage: excess current, overheating, armature slam, contact bounce/arcing. Undervoltage: armature may pick up but not seal -> high coil current/burnout, weak contact pressure, arcing, welding. (EM Ch6 Pt1, p.140; IMC Ch5, p.61-62)
- Coil terms: rated, pickup, hold-in (lower), dropout; electrically held contactors are sensitive to voltage dips. (EM Ch6 Pt1, p.140)
- AC vs DC coils not interchangeable. AC inrush is 5-20x sealed current (open air gap lowers reactance); AC solenoid inrush at open stroke can exceed 10x. DC coil current is limited by resistance only and constant over stroke. Large DC contactors use pull-in + hold coils. (EM Ch4 Pt4, p.82; EM Ch6 Pt1, p.140-141, 158; IMC Ch5, p.74)
- Armature failing to seat (wear, binding, corrosion, dirt) leaves AC coil in high current: hot/burnout; hum when closed = misalignment. AC coil ohmmeter reading of about 1 ohm on a 2 A/120 V coil is normal. Coil check: lift a lead; zero = short, infinity = open. (EM Ch4 Pt4, TS #2 p.86; EM Ch6 Pt1, p.140, 142; IMC Ch5, p.74)
- Shading coil provides out-of-phase holding flux to prevent chatter (AC force is zero twice per cycle); a broken shading coil makes the contactor very noisy; DC relays do not need one. AC cores laminated, DC solid; permanent air gap in closed circuit prevents residual-magnetism sticking. (EM Ch6 Pt1, p.140-142; IMC Ch5, p.52-57)
- Coil turn-off spikes: hundreds to thousands of volts; suppress with RC module across coil (especially with PLC solid-state outputs), clamp diode, or MOV/back-to-back zeners as close to the load as possible. (EM Ch6 Pt1, p.141; EM Ch9 Pt1, p.213, 215; EM Ch7 Pt1, p.161; IMC Ch1, p.7-9)
- DC coil suppression: reverse-biased diode across coil (clamps to about 0.7 V); installed forward-biased it shorts the coil. Observe polarity. (EM Ch9 Pt1, p.213; IMC Ch1, p.8-9)
- AC coil suppression: MOV rated above coil voltage (about 140 V on 120 V coil); millions of ohms normally, 2-3 ohm above rating, responds in 3-10 ns. (IMC Ch1, p.7-8; EM Ch9 Pt1, p.215)
- Transistor-driven relay coil needs reverse-biased flyback diode. (EM Ch7 Pt1 Fig 7-5, p.161; IMC Ch17, p.156; IMC Ch65, pp.523-524)
- Contacts: silver alloy; do not file/clean silver (oxide conducts), clean copper contacts; replace in sets. Failure causes: arcing erosion (dominant), excess current, slow closing, excessive operating frequency. (EM Ch6 Pt1, p.142-144)
- Arc severity rises with V, I, DC (no zero crossing), inductive load, slow separation; arcs also on closing/bounce. DC arcs do not self-extinguish. (EM Ch6 Pt1, p.143; IMC Ch5, p.62-63)
- DC contactors: larger air gap, faster, clapper type, series blowout coils + arc chutes (inspect/replace before burn-through); contacts wired in series to add gap; DC is harder to interrupt than AC. (EM Ch6 Pt1, p.143-144; IMC Ch33, p.255-257; IMC Ch5, p.62-63)
- Vacuum contactors: sealed bottle, arc extinguishes quickly, high endurance; for high switching frequency, heavy duty, >600 V (IMC: medium voltage 1-35 kV). (EM Ch6 Pt1, p.144; IMC Ch5, p.64)
- Large contactor PM checklist: contact wear/wipe, shunt terminals, armature free movement, blowout structure, coil, spring tension, air gap. Short contact life/welding often from undervoltage or excessive jogging. (EM Ch6 Pt1, p.144; IMC Ch5, p.61-62)
- Solid-state contactor/SCR: silent, no wear, high switching rate; needs heat sink; SCRs usually fail shorted; dv/dt false triggering from inductive loads -> RC snubber; zero-fired control reduces EMI. SCR test lamp circuit: always on = shorted, never lights = open. (EM Ch6 Pt2, p.147-150; EM Ch9 Pt3, p.224-228)

## Overload relays and motor protection
- Fuses/breakers protect circuit (short circuit/ground fault); OL relays protect the motor from sustained overload/locked rotor/phase loss; breakers do not protect against moderate overloads (10 A FLC motor at 15 A on 20 A breaker). (EM Ch6 Pt3, p.152; IMC Ch1, p.7; IMC Ch4, p.35; EM Ch8 Pt1, p.183)
- Motor starting: first half-cycle up to ~20x FLC, then 4-8x for seconds; locked-rotor typically 600% (300-800%). OL must tolerate start but trip on sustained overload: time delay, separate current-sensing and contact sections. (EM Ch6 Pt3, p.151-152; EM Ch5 Pt3, p.105; IMC Ch4, p.35-36)
- Trip class 10/20/30 = trip within 10/20/30 s at 600% FLA; high-inertia may need Class 30. Investigate cause before repeated resets. (EM Ch6 Pt3, p.153)
- Thermal OL: heater in each phase heats eutectic alloy (solder pot; must cool 2-3 min to reset) or bimetal (about 2 min); opens NC OL contact in series with starter coil; heater has thermal memory. (EM Ch6 Pt3, p.153-155; IMC Ch4, p.37-40)
- Heater selection by manufacturer table from nameplate FLA, assumes SF >= 1.15 and temp rise <= 40 C protecting to 125%; chart calibrated for 115% FLC, use next larger heater for 125%. If one heater opens, replace all three. Use the chart matching the specific relay. (EM Ch6 Pt3, p.155, 158; IMC Ch4, p.37-39)
- Thermal OL is ambient sensitive (cool = slower trip); ambient-compensated bimetal available; bimetal knob 100% = heater rating, set to 85% cold / 115% hot to avoid nuisance trips; magnetic overloads not ambient sensitive. (EM Ch6 Pt3, p.155; IMC Ch4, p.37, 40, 43)
- Reset: manual most common; automatic only where sudden restart is not hazardous. (IMC Ch4, p.40-41; EM Ch2 Pt4, p.35)
- Electronic OL: CT-based, no heaters, class switches (10/15/20/30), 5:1 FLA range, phase-loss detection, +/-2% repeat accuracy, ambient insensitive, saves up to 24 W per starter; microprocessor OLs add ground fault, unbalance, reversal, over/undervoltage, start-count lockout. (EM Ch6 Pt3, p.156-157; IMC Ch4, p.43)
- Dashpot (magnetic) OL: series coil pulls piston through oil; delay set by viscosity/orifice; trip current adjusted by shaft length. (IMC Ch4, p.44-46)
- NEC: one OL sensor suffices for DC/single-phase; 3-phase needs all three lines. Three single-pole relays with NC contacts in series or one 3-element relay. (EM Ch8 Pt1, p.183; IMC Ch4, p.41-42)
- Large motors: CTs feed heaters; 150:5 CT with 136 A primary gives 4.533 A secondary; heaters sized for secondary. (IMC Ch4, p.50-51; IMC Ch38, p.295)
- Dual-element time-delay fuse: thermal element + short-circuit element; passes starting current briefly. Non-time-delay fuses hold ~5x for ~1/4 s; time-delay ~5x up to 10 s. (EM Ch6 Pt3, p.157; EM Ch8 Pt1, p.182-183; IMC Ch4, p.36)
- Built-in thermal protectors (auto/manual reset, RTDs/thermistors in windings) supplement OL relays; OL relays do not sense winding temperature. Thermistor embedded in stator trips starter coil on overtemperature. (EM Ch2 Pt4, p.35; EM Ch4 Pt3, p.78; EM Ch5 Pt7, p.127-128; IMC Ch14, p.138)
- Repeated OL trips: compare nameplate FLC with ammeter in each phase. Balanced near FLA = look at connections/ambient; uniformly high = overloaded load/bearing/brake; unequal = internal winding fault (book: two high + one normal -> shorted winding; one high -> grounded phase) [as stated by book]. Other causes: loose connections, high ambient, wrong wire size. Overloads typically trip 115-125% FLC. (IMC Ch3, p.33; IMC Ch49, p.423-426; EM Ch5 Pt8, p.131)
- Drive OL is based on programmed nameplate and does not protect the feeder; use external OL if multiple motors on one drive. (EM Ch10 Pt2, p.248)
- Locked-rotor limit: max accel time <=200 hp high-inertia about 20 s; about 150 start-seconds per day; about 20 starts of 3 s per hour for capacitor-start motors. (EM Ch5 Pt8, p.129, 131)

## NEC Article 430 sizing
- Use FLC tables for conductor and SC/GF device sizing (430.247 DC, .248 1-ph, .249 2-ph, .250 3-ph); nameplate FLA for overload (430.6(A)(1)). Tables do not apply to low-speed/high-torque or multispeed motors. (EM Ch5 Pt7, p.126-127; IMC Ch47, p.387)
- Branch conductor ampacity >= 125% of table FLC (430.22); termination temperature per 110.14(C): 60 C column for <=100 A / 14-1 AWG, 75 C for >100 A; NEMA design B/C/D marked motors may use 75 C. Examples: 42 A -> 52.5 A -> 6 AWG THW (EM; book text 15 hp/230 V but uses 10 hp/208 V value - check table); 30 hp 230 V 80 A -> 100 A; 77 A -> 96.25 A -> 1 AWG. (EM Ch5 Pt7, p.126-127; EM Ch8 Pt1, p.181; IMC Ch47, pp.391-394, 403-404)
- Sample table FLA: 3-ph 460 V: 10 hp 14 A, 30 hp 40 A, 100 hp 124 A, 150 hp 180 A; 208 V 40 hp 114 A; 230 V 100 hp 248 A; DC 240 V 40 hp 140 A, 100 hp 341 A; 1-ph 230 V 3 hp 17 A. Two-phase 3-wire common carries 1.41x. Synchronous table values are at unity PF: x1.1 for 90% PF, x1.25 for 80%. (IMC Ch47, pp.388-391, 404)
- Overload (430.32(A)(1)) on nameplate FLA: 125% if SF >= 1.15 or temp rise <= 40 C; 115% for others; up to 140% if motor will not start (otherwise shunt OL during start, 430.35). EM states 125%, 140% if inadequate. Examples: 23 A SF1.25 -> 28.75 A; 72 A -> 90 A; 96 A sync -> 110.4 A; 46 A SF1.00 -> 52.9 A. (EM Ch8 Pt1, p.183; IMC Ch47, p.394, 403-404; IMC Ch49, p.424)
- SC/GF device % of table FLC (430.52), AC squirrel-cage design B: non-time-delay fuse 300%, dual-element 175%, instantaneous breaker 800% (1100% energy-efficient B), inverse-time breaker 250%; wound rotor 150/150/800/150; DC 150/150/250/150; synchronous 300/175/800/250. Round up to next standard (240.6) if needed; if motor will not start: dual-element 225%, inverse-time 400%. (EM Ch8 Pt1, p.183; IMC Ch47, p.395-397)
- Worked: 100 hp 240 V: 248 x 1.75 = 434 -> 450 A fuse; 10 hp 208 V inverse breaker 30.8 x 2.5 = 77 -> 80 A; 77 A dual-element 134 -> 150 A; 40 hp DC instantaneous 140 x 2.5 = 350 A; 150 hp 440 V inverse breaker 180 x 2.5 = 450 A. (EM Ch8 Pt1, p.183; IMC Ch47, p.395, 398-401, 404)
- Feeder conductor (430.24): 125% of largest FLC + sum of others (50/30/10 hp 460 V -> 135.25 A; 242.75 A -> 250 kcmil). Feeder SC device (430.62(A)): largest branch device + sum of others' FLC, next std size not exceeding (304 -> 300 A). Ampacity sizing ignores starting dip/voltage drop. (EM Ch8 Pt1, p.181-182; IMC Ch47, p.401-402, 405-406)
- Locked-rotor current from code letter (NEC 430.7(B)) or 430.251(A)/(B) tables (460 V: 10 hp 81 A, 50 hp 363 A, 100 hp 725 A, 150 hp 1085 A). 3-ph LRA = kVA/hp x hp x 1000/(1.732 E), e.g. 200 hp 480 V code J ~1922 A; 15 hp code J 480 V ~135.5 A. Code letter != NEMA design letter. (EM Ch2 Pt4, p.34; EM Ch5 Pt6, p.117-118; IMC Ch36, p.277-279; IMC Ch47, pp.385, 394-396, 404)
- Code letters (kVA/hp): A <=3.14; B 3.15-3.54; C 3.55-3.99; D 4.0-4.49; E 4.5-4.99; F 5.0-5.59; G 5.6-6.29; H 6.3-7.09; J 7.1-7.99; K 8.0-8.99; L 9.0-9.99; M 10.0-11.19; N 11.2-12.49; P 12.5-13.99; R 14.0-15.99; S 16.0-17.99; T 18.0-19.99; U 20.0-22.39; V 22.4+. (EM Ch2 Pt4, p.34; IMC Ch36 Fig 36-3, p.278)
- Controller: must make/break locked-rotor current; hp rating >= motor hp; stationary <=2 hp, <=300 V may use general-use switch >= 2x FLC. Starters, VFDs, soft starters are controllers. (EM Ch8 Pt1, p.184)
- Disconnect: ampere rating >= 115% FLC (125 hp 460 V: 156 -> 179 -> 200 A); in sight (<=50 ft) of controller and motor else lockable open (430.102); isolating switch has no interrupt rating. Drives: controller disconnect in sight of controller; motor disconnect in sight of motor. (EM Ch1 Pt2, p.10; EM Ch8 Pt1, p.185; EM Ch10 Pt2, p.248)
- Motor branch circuits protected for overload AND ground fault/short circuit; Art. 430 is the longest article; 440 A/C. (EM Ch1 Pt2, p.10)
- Grounded control circuit must switch the hot leg so a ground fault cannot start motor or bypass stop/safety devices. (EM Ch8 Pt1, p.185-186)
- Undersized fuses/breakers cause nuisance trips on start; locked-rotor causes voltage sags/flicker. (EM Ch5 Pt3, p.105; EM Ch8, p.209)
- Local code supersedes NEC; NEC not law until adopted. (IMC Ch1, p.3-4)

## Starting methods overview and across-the-line
- Locked-rotor current about 6x FLC (no CEMF), falls with speed; jammed motor burns out quickly. (EM Ch8 Pt2, p.187-188; EM Ch5 Pt3, p.105)
- Across-the-line allowed size set by utility (some allow >1000 hp, some require reduced voltage above ~100 hp). Methods to cut inrush: resistor/reactor, autotransformer, wye-delta, part-winding, soft starter. Reduced-voltage starting limits line disturbance and torque shock. (IMC Ch1, p.1-3; IMC Ch36, p.277-279; EM Ch8 Pt2, p.191)
- Torque scales with V^2: 50% voltage = 50% current, 25% torque. (IMC Ch36, p.279)
- EM Table 8-1 (NEMA design B; motor/line current/torque %): autotransformer 80% tap 64/64/64, 65% tap 42/42/42, 50% tap 25/25/25 (start torque 115/76/45% FL; line current 307/164/75% FLC); part-winding 65% current, 50% LRT; wye-delta 33% (line 198% FLC, torque 60% FL); full voltage 600% FLC, 180% FL torque. (EM Ch8 Pt2 Table 8-1, p.191) Note IMC says wye-delta torque about 1/3. (IMC Ch39, p.300-301)
- Load matching: gear drives need soft/low-speed start; large inertia loads need high starting torque/low current. (IMC Ch1, p.3)
- Open vs closed transition: closed (motor never disconnected) = less disturbance; open = surge, worst at low speed. (EM Ch8 Pt2, p.195)
- Sequence starting: timers/permissive aux contacts to stagger inrush (10 s apart); overload of any motor or STOP drops all. Welded 2M/3M contact or permissive wired NC defeats sequencing. (IMC Ch20, pp.171-174; IMC Ch31, p.233-247)
- Contact race: add ~1 s off-delay timer in place of a memory relay. (IMC Ch48, p.411)

## Wye-delta starting
- Stator wye for start, delta for run; delta start current = 3x wye; wye phase V = line/1.732; torque falls to about 1/3. Needs all six leads and a motor designed for delta at run voltage; single-voltage 3-lead motors unusable. Dual-voltage 12-lead: make high/low connection, use T10-T12 for T4-T6. (EM Ch8 Pt2, p.192-193; IMC Ch39, pp.300-303, 306)
- Three contactors: main 1M (M1), delta 2M (M2), wye S; S and 2M interlocked (NC aux in each other's coil rung) - both on = line-to-line short. 1 s on-delay (TR2) between S and 2M prevents a contact race (2M before S = delta start). (EM Ch8 Pt2, p.192-193; IMC Ch39, pp.303-306)
- Timing: 1M+S close (wye), TR times out, S drops, 2M closes. Triggers can be speed or current based. (IMC Ch39, pp.303-309)
- OL heaters in delta phase windings: size to FLA/1.732 (165 A -> 95.3 A). (IMC Ch39, p.307)
- Wiring error: wrong phasing makes motor stop and reverse at transition; number leads. (IMC Ch39, pp.303-304)
- Open transition causes line transients (surge ~ phase difference between motor voltage and source); closed adds contactor 1A with resistors. (EM Ch8 Pt2, p.192-193; IMC Ch39, p.304)
- Troubleshooting: stuck in wye = open TR/S/2M coil or blown control fuse; fuse blows on Start = shorted coil; starts only in delta = S or 1M path open. (IMC Ch39, p.310)

## Part-winding starting
- Dual-voltage (230/460) motor run at low voltage with two parallel windings (T1-T3, T7-T9, T4-T5-T6 tied); first winding gives about 65-66% LRC and about 50% LR torque (90% FL torque). Second winding after 2-3 s (typ. 2 s). (EM Ch8 Pt2, p.194-195; IMC Ch40, p.311-313)
- Cheapest, not adjustable, light starting loads only (centrifugal pumps, fans, blowers, A/C, refrigeration); not heavy-inertia (winding thermal limit). Closed transition inherently. (EM Ch8 Pt2, p.194-195; IMC Ch40, p.313-314)
- Overloads per winding: heaters at 1/2 nameplate, OL contacts in series; wrong lead order (T8/T9 swapped) makes second winding fight rotation -> very high current. Needs manufacturer approval; delta-connected dual-voltage not acceptable. (EM Ch8 Pt2, p.194-195; IMC Ch40, p.313)
- Three-step variant: first winding through series resistors (~50% V), shorted after ~2 s, second winding after another ~2 s. Watchdog timer (~2x second-winding delay) drops control relay if 2M does not pull in. (IMC Ch40, pp.314-315)

## Autotransformer starting
- Taps 50/65/80%; torque falls as V^2; highest torque per line amp of reduced-voltage starters; lowest line current; transfer at ~75% speed. Typically two transformers in open delta; squirrel-cage only. (EM Ch8 Pt2, p.191-192; IMC Ch38, p.294-296; EM Ch3 Pt3, p.56-57)
- Closed transition: C1/C2 (S, R) interlocked mechanically and electrically; NEMA size 5 and smaller typically open, size 6+ closed (S1/S2). Autotransformers dropped out in run. (EM Ch8 Pt2, p.191-192; IMC Ch38, pp.294-297)
- Troubleshooting: S coil open/CR fault: motor sits until TR then jumps to full voltage; R coil open: runs reduced then drops out; failed S2/R leaves partial-winding acceleration -> OL trip. (IMC Ch38, p.299)

## Resistor and reactor starting
- Primary-resistance: resistors in each line shorted by timer-controlled contactor; heat-limited; multi-stage. Transition by time (cheapest), speed (Hall) or current (CT). (EM Ch8 Pt2, p.191; IMC Ch37, pp.287-290)
- Reactors: inductive reactance, current rises exponentially to limit inrush. Faults: failed step timer/contactor -> stuck at low speed; shorted aux contact skips steps -> full-voltage start. (IMC Ch37, pp.290-293)

## Soft starters and solid-state reduced-voltage starting
- Soft starters ramp voltage (about 2-30 s), current limit 200-400% FLA; modes: soft start with initial torque, kick start, current-limit, dual-ramp, full-voltage (0.25 s), tach linear accel, preset slow speed (7%/15%), soft stop (0-120 s). (EM Ch8 Pt2, p.195-196)
- Antiparallel SCR pairs; start contactor C1 and run/bypass C2; ramp by time, current or tach until full voltage, then bypass. (EM Ch9 Pt3, pp.225-227)
- Soft starters are not VFDs; VFD ramp is smoother (accel few s to 120+ s). (EM Ch10 Pt2, pp.249-250)
- Voltage control for speed (not starting) is only for small fractional-hp fan loads: triac controls rated for inductive loads; single-phase motors with centrifugal switch cannot be voltage-controlled. (IMC Ch42, pp.332-334)
- VFD bypass: isolation and bypass contactors mechanically and electrically interlocked; isolation opens before bypass closes; DC drives cannot be bypassed. (EM Ch10 Pt2, p.247; EM Ch10 Pt3, p.258)

## Wound-rotor and synchronous motor starting
- Wound-rotor: start with full rotor resistance reduced to zero; high torque at low current (~200% for ~20 s vs 400-550% for cage); highest starting torque per ampere; used >= ~300 hp or gear drives. Reverse by swapping stator leads. (EM Ch5 Pt3, p.107; EM Ch8 Pt5, p.208-209; IMC Ch44, pp.350-351)
- Timed starting: TR1..TR3 close S1..S3 shorting resistor banks (3 s steps); starting resistors lower wattage than speed-control resistors; micro limit switch blocks start unless full resistance in; frequency-relay control self-adjusts to load; speed control: start in lowest speed, going lower requires stop. (IMC Ch44, pp.352-357; IMC Ch48, pp.412-415)
- Fault: stops at 2nd speed = TR2 or S2 coil open. (IMC Ch44, p.357)
- Synchronous: not self-starting; starts as induction via amortisseur then DC applied near sync speed (never start with excitation); discharge resistor across field during start; many start across the line, or autotransformer/reactor/wye-delta. Out-of-step relay; PFR drops out at ~90% sync speed. Fault: erratic start = damaged amortisseur. (EM Ch5 Pt3, p.107-108; EM Ch5 Pt8, p.132; IMC Ch45, pp.358-364)

## DC motor starting
- Starting current limited only by low armature resistance; small DC motors start across the line; larger use series armature resistors shunted by timers (definite-time, current acceleration, CEMF acceleration) or variable voltage (SCR). Keep shunt field at full voltage; start with max field. (EM Ch5 Pt2, p.96-99; EM Ch8 Pt2, p.196-197; IMC Ch33, pp.255-259)
- Field-loss relay (FCR, current relay) in series with shunt field permits armature contactor only when field current flows; loss of field -> runaway; replacement must match coil current. (EM Ch5 Pt2, p.99; IMC Ch33, pp.256, 259)
- DC drives: current limit protects semiconductors; field-loss detection mandatory; DC drive cannot be bypassed. (EM Ch10 Pt3, p.259-261; IMC Ch34, pp.262-265)

## Reversing and interlocking
- Reverse 3-phase by swapping any two leads (NEMA L1/L3 or T1/T3); two contactors, ONE overload set. Both on = phase-to-phase short. (EM Ch2 Pt3, p.30-31; EM Ch5 Pt3, p.104-105; EM Ch8 Pt3, p.198-200; IMC Ch29, p.213-214)
- Interlock layers: mechanical (dashed line = mechanical, do not wire), double-acting pushbuttons (supplement), NC aux contact of each contactor in series with the other's coil. Mechanical interlocks do fail. Must press stop before reversing with NC-aux only; wiring aux NO/wrong coil defeats it. (EM Ch2 Pt1, p.19-20; EM Ch8 Pt3, p.198-200; IMC Ch29, pp.213-218, 224)
- Limit switches (NC) in series with each direction's coil for overtravel. Drum switch gives no OL protection. (EM Ch4 Pt1-2, p.65-67; EM Ch8 Pt3, p.200-202)
- Single-phase: split-phase swap start OR run leads, never both; capacitor-start must let motor slow so centrifugal switch recloses. PSC reversible by switching capacitor. (EM Ch2 Pt3, p.27-28; EM Ch5 Pt4, p.109-112; EM Ch8 Pt3, p.201; IMC Ch29, p.215)
- Reversal troubleshooting: reverse pushbutton drops forward but reverse does not pull in -> check reverse coil, NC F aux, NC half of FORWARD button, NO half of REVERSE, mechanical interlock. (IMC Ch49, p.426)
- DC: reverse armature (preferred, less arcing) or field; compound reverse armature only; series reversing supply polarity does not reverse. DC reversing needs F/R interlock. VFDs need no electrical F/R interlock. (EM Ch5 Pt2, p.95-96; EM Ch8 Pt3, p.202; EM Ch10 Pt2, p.250-251; IMC Ch32, p.251-252)
- Swapped phases can shear gears, unscrew submersible impellers. Phase-reversal relays protect. (EM Ch2 Pt3, p.30-31; IMC Ch12, p.124)

## Jogging and inching
- Jogging = repeated closure at full voltage for small movements; inching = reduced voltage (separate contactor feeding resistors/reactors/transformer). Prevent holding contact from sealing; jogging requires starters rated for jogging duty; excessive jogging stresses starter and motor. (EM Ch8 Pt3, p.202-203, 209; IMC Ch1, p.7; IMC Ch30, pp.225, 227-231)
- Hazard: double-acting JOG button can re-make NC before M aux reopens, motor keeps running; safer: control relay CR provides seal-in (JOG energizes M only) or Run-Jog selector. (EM Ch4 Pt1, p.62; EM Ch8 Pt3, p.202-203; IMC Ch30, pp.227-229; IMC Ch2, p.15)

## Braking, plugging, stopping
- Stopping options: coast, faster stop, brake holding. (IMC Ch1, p.7)
- Plugging: reverse connection for retarding torque; high heat/current; reversing contactor often larger; derate (>5/min). Zero-speed (plugging) switch (e.g. 50-200 rpm) drops reverse contactor; timed plugging: too short stops early, too long reverses. Manual: no holding contact on reverse. (EM Ch8 Pt4, p.204-205; IMC Ch43, pp.342-348)
- DC dynamic braking: armature across braking resistor, shunt field excited; lower ohms = faster stop; weakens at low speed, cannot hold load, no wear. (EM Ch8 Pt4, p.205-206; IMC Ch43, pp.339-341)
- AC DC-injection braking: rectified DC (transformer + bridge + current-limit resistor) to stator; off-delay timer sets time (too short = incomplete stop, too long = stator overheat); AC and DC brake contactors interlocked. (EM Ch8 Pt4, p.206; EM Ch9 Pt1, p.213; IMC Ch43, pp.341-342)
- Friction brakes: spring-set, solenoid-released, fail-safe, hold at standstill; manual release on brake motors. (EM Ch8 Pt4, p.206-207; IMC Ch43, pp.338-339)
- Drive braking: regen raises DC bus; dynamic braking resistor on bus; regenerative needs active front end; DC injection with run lockout. Four-quadrant DC drive returns power to line. (EM Ch10 Pt2, p.249; EM Ch10 Pt3, pp.260-261)

## Multispeed motors
- Consequent-pole: one winding, 2:1 speed; 6 leads; series-delta vs parallel-wye. Constant torque if series-delta is low speed; constant hp if series-delta is high speed. Starter needs 3-pole + 5-pole (shorting contactor) for one winding; separate-winding: two interlocked 3-pole starters. (EM Ch5 Pt3, p.105-106; EM Ch8 Pt5, pp.207-208; IMC Ch41, pp.318-319)
- NEMA 6-lead per EM: HIGH parallel wye L to T6-T4-T5 with T1-T2-T3 joined; LOW series delta L to T1-T2-T3. IMC Fig 41-5: LOW = T1-T3 with T4-T6 tied; HIGH = T4-T6. Conflicting tie conventions; follow nameplate. (EM Ch5 Pt3, p.105-106; IMC Ch41, p.319)
- Separate overloads per winding; conductors for highest-FLC winding; controller hp >= highest; table FLC not applicable (use nameplate); test rotation at each speed before coupling. (EM Ch8 Pt5, pp.207-209; IMC Ch47, p.387)
- Controls: Stop before speed change or PR permissive relay (low first, accelerate to high); stacked buttons and CR electrical interlocks. Three-/four-speed motors use two windings. (IMC Ch41, pp.319-331)
- Pole-changing vs dual-voltage reconnection differ. (EM Ch5 Pt3, p.106-107)

## Relays, SSRs, timers, latching/alternating relays
- EMR: coil/contact isolated; control-relay contacts <= 15 A (IMC about 1-10 A), motors <=1/8 hp. Coils 12/24 VDC, 24/120 VAC; sensitive coils 4 mA at 5 VDC; pickup > dropout. Clapper vs bridge type (bridge handles higher voltage). (EM Ch7 Pt1, p.160-162; IMC Ch5, pp.52-53, 58)
- Contact rating: inrush, continuous, break. Derate lamp loads (inrush 10-15x) to 20%, inductive to 50%. 5 A/125 VAC = 2.5 A/250 VAC; DC ratings lower. Poles/throws/breaks. Wire to socket; manual override can energize loads unexpectedly. (EM Ch7 Pt1, pp.161-163)
- Plug-in pins: 11-pin NC 1-4, 6-5, 11-8; NO 1-3, 6-7, 11-9; coil 2/10. 8-pin: NC 1-4, 8-5; NO 1-3, 8-6; coil 2/7. (IMC Ch5, pp.58-59)
- SSR: optoisolated; triac AC, transistor/MOSFET DC; input 3-32 VDC; typical <10 A, 40 A with heat sink; single-pole. Modes: zero-switching (R, lamps, low EMI), peak, instant-on. Pros: no bounce, long life; cons: spike sensitive, leakage/on-resistance heat, fails shorted (load always on). Latching in 3-wire needs holding relay or SCR latch. (EM Ch7 Pt2, pp.163-166, 179; IMC Ch5, pp.58-61; IMC Ch64, p.515)
- Timer types: motor-driven, pneumatic (0.05-180 s, ~+/-10%), solid-state, clock; pneumatic unaffected by ambient. On-delay: contacts delay on energize, revert instantly; off-delay: change instantly, delay on de-energize. Electronic off-delay requires continuous power plus trigger input; wire per manufacturer pin chart. (EM Ch7 Pt3, pp.167-171; IMC Ch7, pp.84-93)
- One-shot, recycle; PLC TON/TOF/RTO. 8-pin on-delay: coil 2/7, contact 1/3. (EM Ch7 Pt3, pp.168-171; IMC Ch49, pp.429-432)
- Latching relays: mechanical or magnet; avoid hazardous restart loads. Alternating relay equalizes duplex pump run time. (EM Ch7 Pt4, pp.172-175)
- Relay logic: AND series, OR parallel, NOT NC, NOR series NC (multi-station stop). (EM Ch7 Pt5, pp.176-178; IMC Ch28, p.206)
- Pilot devices drive control relay when contacts are insufficient (PSCR, FSCR). (IMC Ch8, pp.96-98; IMC Ch21, pp.175-177)
- Flow/airflow switches prove cooling or lube flow before start. (IMC Ch10, pp.107-111; IMC Ch27, pp.202-204; IMC Ch48, pp.415-418)
- Pressure/float differential prevents short-cycling; snap action required; waterlogged tank cycles motor. (EM Ch4 Pt2, pp.69-70; IMC Ch8, pp.95-96; IMC Ch14, p.133; IMC Ch51, p.442)
- Contact bounce harmless to relays but counted by fast inputs. (IMC Ch51, p.443)
- Hermetic start devices: no centrifugal switch; hot-wire, current, PTC solid-state (2-3 min cool-down), potential relay; drop out ~75% speed. (IMC Ch14, pp.133, 138-139; IMC Ch36, pp.280-285)
- Prox sensors 2-wire off-state leakage 1-2 mA can false-ON inputs; sensors are pilot devices. (EM Ch4 Pt3, p.72)

## Phase failure, voltage unbalance, voltage limits
- Single-phasing: running motor keeps running; remaining lines carry about 1.73x (EM: nearly double); will not start; overheats; high-pitched sound; correctly sized OLs should trip. Phase-failure/phase-reversal relays protect. (EM Ch2 Pt3, p.30-31; EM Ch5 Pt3, p.105; IMC Ch12, p.124)
- NEMA +/-10% (414-506 V on 460 V); keep within 5% target. At 110%: FL current about -7%, starting +10-12%; at 90%: FL +11%, starting -10-12%. Dual-voltage wrongly connected burns up. (EM Ch2 Pt4, p.32; EM Ch5 Pt7, p.127; IMC Ch12, p.124)
- Unbalance % = max deviation from average / average x 100 (496/460/472 -> 4.2%). NEMA <=1%; act >=2%; do not run >5%; current unbalance 6-10x voltage unbalance. Heat rise approx 2 x (%)^2 (4.2% -> ~35%); 3.5% -> ~25 C rise. (EM Ch5 Pt7, pp.127, 131-132; IMC Ch12, p.125) [EM worked example arithmetic inconsistent]
- Causes: single-phase loads, blown fuse on PF capacitor bank, utility; leading cause of motor failure. SF 1.15 helps. (EM Ch5 Pt8, pp.131-132; IMC Ch12, p.125; IMC Ch47, pp.384-385)
- Solid-state phase monitor relays protect unbalance and reversal; auto-reset. (IMC Ch12, p.125; EM Ch6 Pt3, pp.156-157)
- Drives: input phase loss, undervoltage protection. (EM Ch10 Pt2, p.248)
- Megger tests on drive-fed motors: disconnect motor from drive. (EM Ch9 scenarios, p.236)

## Safety, lockout
- Lockout/tagout: stop, open disconnect, personal lock, release stored energy, live-dead-live; each person removes own lock. Check-test-check meter. Controls assumed live. Drive bus caps: wait 5 min. Capacitors NEC Art. 460 discharge within 1 min; verify. (EM Ch1 Pt2, pp.9-10; EM Ch10 Pt2, p.254; EM Ch1 Pt1, p.5; IMC Ch49, p.421)
- E-stop: maintained mushroom NC; OSHA requires manual reset. Fused jumper across pushbutton helps measure coil voltage. (EM Ch4 Pt1, pp.62-64; IMC Ch49, pp.427-428)
- Ohmmeter finds open coil, usually not shorted; ohmmeter needs power off. (IMC Ch49, pp.426-427)
