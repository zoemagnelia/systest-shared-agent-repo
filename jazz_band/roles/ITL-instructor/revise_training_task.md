# Task: REVISE the training draft per Zoe's comments + restructure for the interactive webapp

Edit the existing ./training_material/itl_training.json (read it first). The webapp now supports a richer
schema -- use it. Keep status "draft"; update updatedAt. Per POLICY, summarize changes and request approval.

## SCHEMA (use steps[] and faults[] where noted; body is light markdown: "- " bullets, **bold**, `code`, blank line = paragraph)
{
  "title": str, "updatedAt": ISO8601, "status": "draft", "source": str,
  "sections": [
    { "heading": str,
      "body": str (optional intro),
      "steps": [ {"label": str, "note": str(optional)} ]   (optional -> renders as a CHECKABLE checklist),
      "faults": [ {"name": str, "when": str(optional), "severity": "CRITICAL" or null, "procedure": str} ]  (optional -> expandable cards)
    }
  ],
  "todos": [ str ]   (open items for Zoe)
}

## ZOE'S EDITS (apply exactly)
1. REMOVE the "Roles and responsibilities" section entirely (this training is just how to RUN the lab).
2. In the Power-on section, REMOVE this text: "Handbook 5.1.4: reset the E-Stop circuit after every
   Veristand deploy (press E-Stop, pull, press green Reset) - the checklist does not list this step;
   confirm with Zoe/lab SMEs which is current. Handbook also lists turning on lab cameras (not in checklist)."
3. In the Running-a-test section, REPLACE the data-logging paragraph (the one about HRRs recording passively
   at Low priority, 1 TB, dynamic upload 60 min, ITL HRR IDs, etc.) with simply: "Start HRR and Veristand recording."
4. REMOVE the pilot-side checklist content from the Running-a-test section (Test Director training only).
5. REMOVE the "Abnormal and emergency procedures" section. Add a TODO: "Rewrite the Abnormal & Emergency
   procedures section -- Zoe to do."
6. REMOVE the "Common pitfalls" section.
7. ADD a "Fault injection methods" section whose `faults` array has ONE card per fault type that can be
   injected in ITL (from the Operator Checklist / your role-doc catalog): PoDL, eFuse (28/60V), TP (Tuning
   Parameter), PNC (CRITICAL), DC Link (CRITICAL), Inverter GUI (backdoor), Battery VeriStand (WIP),
   MotorKiller, Resolver Faults, Three Phase Faults. For each: name, when (when to use it), severity
   ("CRITICAL" for PNC and DC Link, else null), and procedure (the steps + key safety warnings, e.g.
   "NEVER Short to Ground" for Three Phase; the one-press caution for PNC/DC Link). Keep <CONFIRM_...>
   placeholders flagged as unverified.

## STRUCTURE
- Keep the "READ FIRST: draft status / what is NOT verified" section first.
- Make the Power-on sequence a `steps` checklist (checkable), in order, from the checklist.
- The Fault injection methods section uses `faults` cards (no body list needed).
- Running a test case: short `steps` or body, Test-Director-only.
- Put open items (incl. the abnormal/emergency rewrite and "remove credentials from source docs") in `todos`.
- Keep it accurate and grounded; do not invent values. READ ONLY on sources; never post to Slack.

Write the updated JSON back to ./training_material/itl_training.json (valid JSON). Then summarize what
changed and request Zoe's approval.
