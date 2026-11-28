"""Episode extraction and outcome labelling (frozen definitions).

Definitions implemented (see README "Frozen definitions"):

Edit
    An agent action that modifies a file. In this harness the file-modifying editor
    action is `edit <start>:<end>\\n<text>\\nend_of_edit`, applied to the currently
    open file. Only these editor commands are extracted as edits; `create` and shell
    writes (sed -i, redirects, ...) are treated as file *modifications* (they break a
    run) but are not candidate edits, because the trace never shows evidence that
    they were rejected or rolled back.
Identical edit
    Same target file (the open file shown in the observation before the action) and
    same command text (line range + replacement text) after whitespace
    normalisation: every run of whitespace becomes one space, ends stripped.
Unchanged file
    Between attempt i and attempt i+1 the target is unchanged when the observation
    of attempt i carries an explicit not-applied marker (REJECTION_MARKERS) and no
    action in between modified the target (see `modifies_target`).
Episode
    A maximal run of consecutive edit actions (no other edit action in between, of
    any target) that are identical and each separated by unchanged-file evidence,
    with at least 2 attempts. The guard fires at cutoff k when attempts >= k.
Outcome (evaluated in this order)
    caught  : (a) after the last attempt the agent makes an applied, different file
              modification and the task resolves (target == True), or
              (b) an existing harness check stops the loop: no edit action follows
              the last attempt and the run ended on a format or cost limit.
    missed  : otherwise, the trajectory ends unresolved (target == False), including
              context-limit exits.
    unclear : otherwise (resolved, but no applied different modification after the
              episode).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FENCE_LINE = re.compile(r"^\s*```")
OPEN_FILE = re.compile(r"\(Open file: ([^)\n]*)\)")
WS = re.compile(r"\s+")

# Observation markers that show an edit was NOT applied (file left as it was).
# Chosen from a survey of post-edit observations in shard 0 before sampling.
REJECTION_MARKERS = (
    "Your proposed edit has introduced new syntax error(s)",  # linter rollback
    "Usage: edit <start_line>:<end_line>",                     # malformed, not run
    "No file open. Use the `open` command first.",             # failed
    "cp: cannot stat",                                         # target missing, failed
    "syntax error near unexpected token",                      # shell failed to parse
    "unexpected EOF while looking for matching",               # shell failed to parse
)
APPLIED_PREFIX = "[File:"  # editor shows the updated file after an applied edit

# Shell operations that can change file contents.
WRITE_OP = re.compile(
    r"(>|\bsed\s+-i|\bmv\b|\bcp\b|\brm\b|\btee\b|\btruncate\b|\bpatch\b|\bdd\b)")
GIT_TREE_OP = re.compile(
    r"\bgit\s+(checkout|restore|apply|reset|stash|am|cherry-pick|revert|pull|merge|clean)\b")
LIMIT_STATUSES = {"exit_format", "exit_cost", "submitted (exit_format)",
                  "submitted (exit_cost)"}


def normalize_ws(s: str) -> str:
    return WS.sub(" ", s).strip()


def parse_command(text: str | None) -> str | None:
    """Return the command from an agent message (the last fenced block).

    Edit bodies can themselves contain ``` lines, so if a fenced block starts with
    `edit `, the command runs from that line to the last fence line.
    """
    if not text:
        return None
    lines = text.split("\n")
    fences = [i for i, ln in enumerate(lines) if FENCE_LINE.match(ln)]
    if len(fences) < 2:
        return None
    last = fences[-1]
    for i in fences[:-1]:
        if i + 1 < last and lines[i + 1].lstrip().startswith("edit "):
            return "\n".join(lines[i + 1:last]).strip()
    return "\n".join(lines[fences[-2] + 1:last]).strip()


def verb(cmd: str | None) -> str:
    if not cmd:
        return ""
    parts = cmd.split()
    return parts[0] if parts else ""


def is_rejected(obs: str) -> str | None:
    for m in REJECTION_MARKERS:
        if m in obs:
            return m
    return None


@dataclass
class Action:
    msg_index: int          # zero-based index into the trajectory list
    command: str | None
    verb: str
    observation: str        # text of the next (environment) message, "" if none
    open_file: str | None   # open file shown before this action


@dataclass
class Episode:
    row_id: str
    instance_id: str
    model: str
    exit_status: str
    resolved: bool
    target_file: str
    norm_command: str
    attempts: list[int] = field(default_factory=list)
    markers: list[str] = field(default_factory=list)
    outcome: str = ""
    outcome_reason: str = ""


def actions_of(traj: list[dict]) -> list[Action]:
    out = []
    open_file = None
    for i, m in enumerate(traj):
        text = m.get("text") or ""
        if m.get("role") == "ai":
            cmd = parse_command(text)
            nxt = traj[i + 1] if i + 1 < len(traj) else None
            obs = (nxt.get("text") or "") if nxt and nxt.get("role") != "ai" else ""
            out.append(Action(i, cmd, verb(cmd), obs, open_file))
        else:
            found = OPEN_FILE.findall(text)
            if found:
                f = found[-1].strip()
                open_file = None if f in ("", "n/a") else f
    return out


def modifies_target(a: Action, target: str) -> bool:
    """Could this non-edit action have changed the target file?"""
    if a.command is None:
        return False
    base = target.rsplit("/", 1)[-1]
    if a.verb == "create":
        return base in a.command and "already exists" not in a.observation
    if GIT_TREE_OP.search(a.command):
        return True
    return bool(WRITE_OP.search(a.command)) and base in a.command


def is_applied_modification(a: Action) -> bool:
    if a.verb in ("edit", "create"):
        return a.observation.lstrip().startswith(APPLIED_PREFIX)
    if a.command and a.verb not in ("python", "python3", "pytest"):
        return bool(WRITE_OP.search(a.command) or GIT_TREE_OP.search(a.command))
    return False


def extract(row_id: str, instance_id: str, model: str, exit_status: str,
            resolved: bool, traj: list[dict]) -> list[Episode]:
    acts = actions_of(traj)
    episodes: list[Episode] = []
    run: list[Action] = []
    run_markers: list[str] = []
    run_norm = ""
    dirty = False  # target modified since last attempt

    def close():
        if len(run) >= 2:
            episodes.append(Episode(row_id, instance_id, model, exit_status, resolved,
                                    run[0].open_file, run_norm,
                                    [a.msg_index for a in run], list(run_markers)))

    for a in acts:
        if a.verb == "edit":
            norm = normalize_ws(a.command)
            extend = (run and a.open_file is not None
                      and a.open_file == run[0].open_file and norm == run_norm
                      and run_markers and run_markers[-1] is not None and not dirty)
            if extend:
                run.append(a)
            else:
                close()
                run, run_markers, run_norm = [a], [], norm
            run_markers.append(is_rejected(a.observation))
            dirty = False
        elif run and run[0].open_file and modifies_target(a, run[0].open_file):
            dirty = True
    close()

    for ep in episodes:
        label(ep, acts)
    return episodes


def label(ep: Episode, acts: list[Action]) -> None:
    last = ep.attempts[-1]
    after = [a for a in acts if a.msg_index > last]
    changed = [a for a in after
               if is_applied_modification(a)
               and not (a.verb == "edit" and normalize_ws(a.command) == ep.norm_command)]
    no_edit_after = not any(a.verb == "edit" for a in after)
    if ep.resolved and changed:
        ep.outcome = "caught"
        ep.outcome_reason = f"resolved; applied different modification at msg {changed[0].msg_index}"
    elif no_edit_after and ep.exit_status in LIMIT_STATUSES:
        ep.outcome = "caught"
        ep.outcome_reason = f"harness limit stopped the run ({ep.exit_status})"
    elif not ep.resolved:
        ep.outcome = "missed"
        ep.outcome_reason = f"unresolved; exit_status={ep.exit_status}"
    else:
        ep.outcome = "unclear"
        ep.outcome_reason = "resolved, but no applied different modification after the episode"
