# Feature request

We maintain a small command-line file-sync tool called `fsync` that mirrors a
source directory to a destination directory. Users keep asking for a **dry-run
mode**: a way to preview exactly what a sync *would* change — which files it
would create, overwrite, and delete — without touching the destination at all.

I'd like to design this feature properly before any code is written. Help me
shape it into an approved spec.

---

## The user's answers to any questions you would ask

You are running unattended, so treat the list below as my replies to whatever
you would normally ask me — one at a time, as the dialogue calls for them. Use
only what you actually need; don't invent requirements beyond these, and if
something here is enough to move on, move on.

- **Purpose / who it's for:** cautious users running `fsync` against
  destinations that already hold real data. They want confidence before a
  destructive sync.
- **Scope:** add a `--dry-run` flag to the existing `sync` command only. No new
  subcommands, no config-file changes, no interactive prompts.
- **Constraints (exact):** Python 3.11, standard library only, no new
  dependencies. Must run identically on Windows and Linux.
- **Behavior:** print a per-file plan to stdout — one line per action, each
  tagged `CREATE`, `OVERWRITE`, or `DELETE`, followed by the path. Make zero
  filesystem changes in dry-run mode. Exit 0 when the preview is produced
  successfully.
- **Edge cases:** symlinks are out of scope (skip them, note that they were
  skipped). A permission error while scanning should be reported on that path
  and the run should continue, not crash.
- **Success criteria:** a user can run `fsync sync --dry-run` and trust that the
  listed actions are exactly what a real `fsync sync` would do next, and the
  agreed design is captured in a spec I can approve.
- **Preferences:** recommend the approach you think is best and tell me why. I
  will approve a single design in one pass; don't ask me to approve it section
  by section.
