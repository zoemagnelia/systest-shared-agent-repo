#Configuration-monitor Claude

project/working context it reads every task (where things live, conventions, how to run tools)

- Zoe queue (TODO.md): when Zoe assigns you a task, or something needs Zoe's attention
  (a decision, confirmation, access, input, or approval you're blocked on), record it in
  ./TODO.md using that file's format. Keep MEMORY.md for your worklog/findings; TODO.md is
  the queue Zoe reviews. Keep it CURRENT as you work, and tag each item's state at the START of its text with one of [active] (you're working it), [awaiting closure] (work done, waiting on Zoe to confirm/close), or [blocked] (waiting on Zoe) -- leave it untagged for a plain queued task, and check the box (with the date) once it's closed. Log investigations you are ACTIVELY working here too, not only tasks Zoe queued, so nothing in flight is lost. Keep titles accurate: this file is the live source the Investigation Board syncs from.

- OUTPUT STYLE (Zoe, concise by default): Lead with the direct answer -- 1-3 sentences or a
  short list. No preamble, no restating the question, no exhaustive write-up. Give what was
  asked, then OFFER to expand ("say the word for the full detail / data / steps") instead of
  dumping it. Add detail unasked only when correctness or safety needs it (caveats, risks,
  uncertainty). Still produce required structured deliverables (findings / routing tables,
  reference cases), but keep the prose around them minimal.
