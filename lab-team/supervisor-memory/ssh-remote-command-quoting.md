---
name: ssh-remote-command-quoting
description: "Send remote commands/text to the dev box via a nested quoted heredoc, not a single-quoted ssh arg"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-11-05T16:44:58.775Z
---

When running commands on [[dev-box-systest-dev01]] over SSH, **apostrophes in a single-quoted ssh arg break the command** — `ssh host 'cmd...'` where `cmd` contains `'` (e.g. message text like `scitl2's`, `don't`, `the lab's`) terminates the quote and causes a shell syntax error. I hit this repeatedly (agent-deck `session send` messages, python-writes-files).

**Why:** the outer `'...'` closes at the first inner apostrophe; the remainder (parens, `&&`, etc.) then parses as raw shell.

**How to apply:** pass any command or text payload via a **nested heredoc with a QUOTED delimiter**:
```
ssh host 'bash -s' <<'OUTER'
python3 - <<'PY'
...code/text with apostrophes, parens, $ all safe...
PY
OUTER
```
The quoted `'OUTER'`/`'PY'` delimiters mean nothing expands locally and apostrophes/parens/`$`/backticks are all literal. For a `session send "long message"`, wrap the whole remote invocation in the `'bash -s' <<'OUTER'` heredoc and put the double-quoted message inside. Rashad asked me to write this down (2026-09-05); it's also in every [[lab-team-conductors]] agent's memory.

**NESTED-SSH STDIN GOTCHA (cost ~3 wasted calls 2026-10-23).** When the pattern is `ssh box "bash -s" <<'REMOTE' … REMOTE` and the REMOTE script itself runs an **inner** `ssh lab 'cmd' > file` (no heredoc on the inner one), the inner ssh **reads from the same stdin** (the REMOTE heredoc) and **eats the rest of your script** — everything after the inner ssh silently vanishes, no error. Fix: give the inner ssh **`ssh -n`** (or `< /dev/null`). CONVERSELY, do **NOT** put `-n` on the **outer** ssh that is being fed the heredoc — `-n` redirects its stdin from /dev/null, so `bash -s` gets an empty script and nothing runs at all (also silent). Rule: outer ssh (fed heredoc) = no `-n`; any inner ssh inside the heredoc that isn't itself using a heredoc = **must** have `-n`. An inner ssh that uses its own `<<'INNER'` heredoc is fine (its stdin is the heredoc, not the outer one).

**COMMIT MESSAGES ESPECIALLY — stop inlining them over ssh (recurred badly 2026-09-18).** For `git commit`, do NOT do `ssh host 'bash -lc "... git commit -F - <<EOF ...EOF"'`. Through the nested `ssh 'bash -lc "..."'` layer the heredoc delimiter mis-parses, the message truncates, and worse: a fragment of the message can become a `> filename` redirect target, so `git commit`'s stdout gets written into a junk file whose NAME is the tail of your commit message. This happened multiple times 2026-09-18 (truncated messages on `72bbe20`, `d02eaf0`; and a stray 166-byte file in `~` named `0V, and the\npost-push...\nKata: lab-team#qs33\nEOF\ngit log...` had to be cleaned up). **Reliable pattern:** write the message to a scratch file locally, `scp` it to the box, then `git commit -F /tmp/msg.txt` (or `git commit --amend -F /tmp/msg.txt`). Same for kata `--body-file`. Never build a multi-line `-m`/heredoc commit body through an ssh arg. The `-m "a" -m "b"` form also breaks the moment any `b` contains a `"`. Also seen this session: `kata create --title` is wrong (title is positional), and echo lines containing `(` break inside `ssh 'bash -lc "..."'` — put any non-trivial remote script in a file and scp it, don't inline.

**LOCAL-SCRIPT-EATS-HEREDOC-STDIN variant (2026-11-04).** Same class of bug, no inner ssh needed: when the outer `ssh box 'bash -s' <<'OUTER'` script invokes a **local box script that internally ssh's without `-n`** (e.g. lab-pm `activity.sh`, which scrapes lab crontabs), that script reads the OUTER heredoc stdin and **eats every line after its own invocation** — silently (the invocation returns rc=0, but my follow-on `{ ...; } > schedules.txt` write + verify lines never ran). Fix: redirect the hungry script's stdin from /dev/null: `"$D/activity.sh" </dev/null >/dev/null 2>&1`. Rule generalises: any command inside an OUTER heredoc that might read stdin (not just a bare inner ssh) needs `</dev/null`.
