---
name: handover
description: Manage project handover and knowledge transfer through a baton-passing cycle system. Use when the user requests "handover project", "transfer project knowledge", "create handover document", "onboard to project", "continue previous work", or "project transition". Best used for cross-session project continuity, team transitions, and long-term projects requiring multiple engagement cycles. This skill uses the baton system to maintain project state across sessions.
type: workflow
best_for:
  - Cross-session project continuity (resuming work from previous session)
  - Team member transitions (onboarding/offboarding)
  - Long-term project knowledge transfer
  - Multi-phase project handoffs between teams
  - Preserving institutional knowledge for future work
allowed-tools:
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 10-20 minutes per handover cycle
---

# Project Handover

## Overview

**Projects outlive sessions.** When work spans multiple sessions or involves multiple contributors, the baton system ensures nothing is lost between handoffs. Every handover creates a structured record that the next person (or next session) can pick up from exactly where work left off.

### The Baton System

The baton is a file that captures:
1. **Where we are** — current project status
2. **What we know** — key decisions and context
3. **What's next** — immediate next actions
4. **What to watch** — risks and open questions

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `rag-search` | `rag_search(query, notebook_id)` | Search knowledge base for project context, previous decisions, and related documents |

## The Baton File Specification

```markdown
# PROJECT BATON: <project_name>

## Session Info
- Handed off by: <name>
- Handed off to: <name or "next session">
- Date: <YYYY-MM-DD>
- Session number: <N>

## Current Status
<2-3 sentence summary of where the project stands>

## What Was Accomplished This Session
- [ ] <task 1> — completed
- [ ] <task 2> — completed
- [ ] <task 3> — partially completed (<details>)

## Key Decisions Made
| Decision | Rationale | Impact |
|----------|-----------|--------|
| <decision 1> | <why> | <consequence> |

## Context for Next Session
<Background information the next person needs to understand>
- <context item 1>
- <context item 2>

## Immediate Next Actions (Priority Order)
1. <action 1> — <details, location, how to start>
2. <action 2> — <details, location, how to start>
3. <action 3> — <details, location, how to start>

## Open Questions
| Question | Asked By | Urgency | Status |
|----------|----------|---------|--------|
| <question 1> | <name> | High/Med/Low | Unanswered/Answered |

## Risks and Blockers
| Risk/Blocker | Impact | Mitigation |
|--------------|--------|------------|
| <risk 1> | High/Med/Low | <mitigation or "none"> |

## File Map
<Important files and their current state>
- `path/to/file1` — <status: draft/review/final>
- `path/to/file2` — <status: needs work>

## Resources and References
- <link or path to relevant document>
- <link or path to relevant document>

---
*End of baton. The receiver should read this file first before taking any action.*
```

## Execution Protocol

### Step 1: Read the Baton

**MUST read the baton file before doing anything else.**

```
Baton Location: output/handover/<project_name>/baton.md
```

Read and understand:
- What was last accomplished
- What needs to happen next
- Any open questions or risks
- The current file state

If no baton exists: This is a new project. Start with Step 2 and create the initial baton.

### Step 2: Consult Context Files

Review project context:
```
Context Files (if available):
- output/handover/<project_name>/project_charter.md
- output/handover/<project_name>/decisions_log.md
- output/handover/<project_name>/meeting_notes/
```

Understand:
- Project scope and objectives
- Key stakeholders and their expectations
- Historical decisions and their rationale
- Any constraints or requirements

### Step 3: Execute Next Actions

Follow the "Immediate Next Actions" from the baton in priority order:

```
Execution Checklist
===================
[ ] Action 1: <description>
    Location: <file/directory>
    Status: In progress / Completed / Blocked

[ ] Action 2: <description>
    Location: <file/directory>
    Status: In progress / Completed / Blocked
```

If blocked on an action:
1. Document the blocker in the baton
2. Move to the next action if possible
3. Flag for human review if critical

### Step 4: Integrate Results

Update project files with completed work:
- Save new work to appropriate locations
- Update file statuses in the baton
- Document any changes to project scope or approach
- Note any unexpected findings or issues

### Step 5: Update Documentation

Update all documentation:
- [ ] Update project progress in project_charter.md (if applicable)
- [ ] Add new decisions to decisions_log.md
- [ ] Update any relevant reference documents
- [ ] Clean up temporary files or drafts

### Step 6: Prepare the Next Baton ⚠️ CRITICAL

**This is the most important step. Without this, the project loses continuity.**

Write the next baton with:
1. **What was accomplished** — honest assessment of session output
2. **What remains** — carry forward unfinished work
3. **Updated next actions** — based on current state
4. **New questions/risks** — anything that emerged this session
5. **Updated file map** — current state of all project files

```
CRITICAL: The next baton MUST be written before ending the session.
If the session ends without a baton, the next person will have no context.
```

Save baton to: `output/handover/<project_name>/baton.md`

## Baton Lifecycle

```
Session 1 → Write Baton → Session 2 → Read Baton → Execute → Write Baton → Session 3 → ...
```

Each session:
1. Reads the previous baton
2. Executes planned actions
3. Writes the next baton

## Project Roadmap File

For long-term projects, maintain a roadmap alongside the baton:

```markdown
# PROJECT ROADMAP: <project_name>

## Project Objectives
1. <objective 1>
2. <objective 2>
3. <objective 3>

## Phases
### Phase 1: <name>
- [ ] Task 1.1
- [ ] Task 1.2
Status: Not started / In progress / Complete

### Phase 2: <name>
- [ ] Task 2.1
- [ ] Task 2.2
Status: Not started / In progress / Complete

## Completed Items
- <item 1> — completed <date>
- <item 2> — completed <date>

## Deferred Items
- <item 1> — deferred because <reason>
```

The roadmap is updated periodically (not every session) to track overall progress.

## Troubleshooting

| Issue | Solution |
|-------|----------|
| No baton from previous session | Check for baton in alternative locations; ask project owner; start fresh with context gathering |
| Baton is outdated or unclear | Contact previous session owner for clarification; document uncertainties in new baton |
| Too much work for one session | Prioritize; document what was not completed; set realistic expectations in next baton |
| Project scope has changed | Update project_charter.md; note scope change in baton; flag for stakeholder review |
| Multiple people contributing | Use unique session identifiers; timestamp all batons; maintain chronological order |
| Baton file getting too long | Archive old batons to `baton_archive/`; keep current baton concise |
