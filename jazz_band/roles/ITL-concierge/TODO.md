# Miles Davis (ITL-concierge) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that
needs Zoe's attention (a decision, confirmation, access, input, or approval). Worklog,
findings and references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context / where detail lives>

When done, check the box [x] and keep the line for history.

_Note: Miles is strictly read-only and never writes this file itself. Items here are tracked
by Zoe / the orchestrator and concern Miles's setup._

## Open
- [x] (2026-12-04 / by Zoe; done 2026-12-08 by Zoe) Find a way to have Miles pull up diagrams -- DONE: gated asset pipeline (password-gated /api/concierge-asset; serves only manifest entries with cleared:true) + ITL/SCITL network diagrams and the S4 onboarding slides added; Miles emits ![label](asset:FILENAME). Original ask: let the Ask-ITL concierge surface/serve diagrams in its answers (figure out the mechanism; mind that whatever Miles can show, any webapp user can see -- keep export-controlled/confidential diagrams out).
- [x] (2026-12-04 / by Zoe; done 2026-12-04) Give the Ask-ITL webapp chat PER-USER-SESSION history -- each user session keeps its own conversation and only clears on a webapp refresh, with NO cross-contamination between different users' chats (isolate per session; never share one history server-side). Webapp/server change (server.py concierge endpoint + chat frontend); Miles stays read-only.
- [x] (2026-12-04 / by Zoe; done 2026-12-04) EXPANDED Miles' source access -- added to CONCIERGE_STATIC: ITL-instructor lab_itl_checklist.json; motor_expert knowledge (motors, drives_power_electronics, controls_sensors_plc, starting_protection); power_network_expert operational knowledge (network_primer, network_dashboard, network_dashboard_panels, network_telemetry_schema, esc_event_log_panels). Checklist password redacted in the exposed copy via CONCIERGE_REDACT/_redact_bytes. Verified live. Chose NOT to route to SME agents (keep them free for background work). HELD pending audience clearance: EAR 9E991 deep network internals (esc_switch_port_map, network_architecture, network_distribution, lab_network_topologies).
