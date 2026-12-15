# Task: build initial NEW TEST DIRECTOR training for the ITL, and write it for the webapp

PART 1 -- Learn the lab (READ ONLY):
- Read the ITL Operating Handbook JBM08241 in SharePoint (search "JBM08241" or "Integration Test Lab
  Operating Handbook") via the Microsoft 365 / SharePoint connector.
- Read ./reference/lab_itl_checklist.json (the ITL Operator Checklist v1.1).
- Skim Slack (#integration-test-lab, #itl_test_data_review, #itl_test_planning) for current practice and
  common gotchas.
- Digest the key lab-operation knowledge into MEMORY.md (procedures, roles, power-on/down sequence,
  safety, FAQs) per your standing habit.

PART 2 -- Draft a NEW TEST DIRECTOR training:
- Produce a clear, well-organized "How to run the ITL" training for a brand-new test director: lab
  overview; roles & responsibilities; the power-on sequence; running a test case; power-down; the key
  abnormal/emergency procedures; safety; and common pitfalls. Ground everything in the handbook +
  checklist and cite where useful.
- IMPORTANT: flag the checklist's <CONFIRM_...> placeholders (copied from SCITL 2) as NEEDING
  CONFIRMATION -- never present them as verified ITL values. Note the checklist is ITL-only.

PART 3 -- Write it for the webapp:
- Write the training as JSON to ./training_material/itl_training.json with EXACTLY this schema:
  {"title": string, "updatedAt": ISO8601 string, "status": "draft", "source": string,
   "sections": [ {"heading": string, "body": string}, ... ]}
  (body is plain text / light markdown; multi-paragraph and bullet lines are fine). Make it valid JSON.

PART 4 -- Per POLICY, give Zoe a concise summary of what you produced and REQUEST APPROVAL. The file is
a DRAFT (status "draft") until she approves.

READ ONLY on all sources; never post to Slack; edit nothing outside your own role folder.
