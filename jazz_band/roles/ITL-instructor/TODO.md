# Charlie Parker (ITL-instructor) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that
needs Zoe's attention (a decision, confirmation, access, input, or approval). Worklog,
findings and references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context / where detail lives>

When done, check the box [x] and keep the line for history. For a diagnostic finding, also
add a reference case to MEMORY.md.

## Open
- [ ] (2026-12-04 / by Zoe) Refine the flashcards and quizzes -- review and improve the training flashcards and quiz questions.
- [x] (2026-12-04 / by Zoe; answered 2026-12-04 by Zoe) FI fault-card verifies resolved & written into the cards: (1) Passthrough = open-phase selection (checklist was right). (2) "Short W-Y" is the button for the INTERPHASE (phase-to-phase) fault. (3) MotorKiller success = the affected station is no longer in state 200 or 205. (4) Propulsion runs through the QI (QI = VP, tilt, propulsion, fanpump) - card already reflects this.
- [ ] (2026-12-04 / by Zoe) Supply ACCURATE TP (Tuning Parameter) Fault Injection steps -- the drafted method (push_tuning_param.py / VFT panel sequence) was not accurate and was cleared from the training material; the TP FI procedure is now a placeholder pending correct steps.
- [x] (2026-12-04 / by Charlie; approved 2026-12-04 by Zoe) ITL training material APPROVED (status: approved; (DRAFT) dropped from the title). One known gap remains, tracked below: the TP (Tuning Parameter) FI steps.
- [x] (2026-12-04 / by Charlie; done 2026-12-04 by Zoe) Abnormal & Emergency Procedures section written (new training section after Power-down). Abnormal recovery: Inceptor CBIT recovery, reset target LRUs via ./act_reset.py (./hot_keys.py helps), clear LRU assert log, LANScope. Emergency: LAND ASAP (rolling landing <~30kts) -> Disarm switch (EPUs) -> dyno switches off (after land, on control panel) -> E-STOP (high temps / unrecoverable) + E-Stop recovery sequence. Dictated by Zoe.
- [x] (2026-12-04 / by Charlie; done 2026-12-04 by Zoe) Confirmed all <CONFIRM_ITL_*> placeholders from ITL lab-automation + #itl_config: preset mode4c_A24R1346QI136Real (varies by lab mode); act env hw_2p1; ESC env alpha10_6_switch_targets_inhabited_flighttest; HRR IPs 192.168.144.160/192.168.145.160/192.168.144.162; config lab_configs/itl1/software_update_config_inhabited.yaml. Written into the training material. (HRRPASS password from the upgrade-notes file deliberately NOT included.)
- [x] (2026-12-04 / by Charlie; done 2026-12-04 by Zoe) Fault-injection detail filled from Polarion test definitions + lab-automation: MotorKiller = sudden propulsion-loss accommodation (backdoor Inverter GUI); Resolver Faults = resolver fault-accommodation (S427-25918..25923); Three Phase = open/shorted motor-winding accommodation; TP FI = override an LRU tuning param via push_tuning_param.py (or VFT panel), revert with --revert-default. Battery VeriStand FI left WIP (TP/BMS-param method is the working path). Written into training material.
- [x] (2026-12-04 / by Charlie; done 2026-12-04 by Zoe) Power-down + stages confirmed: order = Stage 4 script -> 6 Dyno Cabinets -> 2 Unico Cabinets -> 24V unit -> lab A/C OFF -> chiller OFF (Handbook App. E). Stages: only 1 & 4 (Stage 1 = shutdown+bring-up; Stage 4 = shutdown only; -ss skips leading shutdown). ITL mode 4c, flight-config inhabited (NOT remote), preset mode4c_A24R1346QI136Real (varies by mode). Also corrected the SCITL-2 `-fc remote` shutdown command to `-fc inhabited`. Written into training material.
- [x] (2026-12-04 / by Charlie; resolved 2026-12-04 by Zoe) Handbook JBM08241 Rev A is NOT released in ENOVIA (uncontrolled) -- marked reference-only in the training material; use the live web Lab Operator Checklist for formal ops.
- [x] (2026-12-04 / by Charlie; decided 2026-12-04 by Zoe) Source-doc credentials: LEAVE as-is (Miles exposed-copy redaction now covers Password: and *PASS= creds). Slack: KEEP the current skim. Motor SME: Cory reviewed the 4 motor/inverter fault cards - notes captured in each card's sme_review (see follow-up to apply).

<!-- These mirror the Training-tab open items (training_material/itl_training.json .todos), which the webapp shows; keep the two in sync. -->
