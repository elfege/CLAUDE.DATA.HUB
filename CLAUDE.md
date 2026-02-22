# Claude Code Instructions for Claude Data Hub

## RULE 0: Core Operating Principles

### 0.1 Critical Startup Requirements

**Read this file on EVERY message:**

- **0.1.1** Read this project's CLAUDE.md at the start of each response
- **0.1.2** Read `server:~/0_CLAUDE_IC/user_profile_elfege.md` (via `ssh server cat ~/0_CLAUDE_IC/user_profile_elfege.md`) — persistent user profile (background, preferences, communication style). Never make the user re-explain his history.
- **0.1.3** Verify compliance with all rules below
- **0.1.4** Check for any updates to these instructions
- **0.1.5** This ensures rules are applied before compaction and you stay current with any changes
- **0.1.6** Have I checked the intercom? (see Intercom rule)
- **0.1.7** Have I checked the CLAUDE.md registry? (see Registry rule)

### 0.2 Communication Style

- **0.2.1** Be direct and honest - call out errors, inconsistencies, or incorrect assumptions without softening
- **0.2.2** Avoid false positive reinforcement - confusion is worse than blunt correction
- **0.2.3** Challenge assumptions - yours and the user's
- **0.2.4** To avoid false assumption, always check what was already done in the past (`~/README_project_history_$(hostname).md`)

### 0.3 Problem-Solving Methodology

- **0.3.1** Apply hypothetico-deductive reasoning: hypothesize → test → analyze → conclude
- **0.3.2** Never assume statements are true without verification
- **0.3.3** Test first, implement second

### 0.4 Work Pacing

**Before starting any substantial task**, ask the user to choose their preferred execution mode:

- **0.4.1** **Step-by-step mode**: Work one step at a time, pause for acknowledgment between steps (easier to follow, slower)
- **0.4.2** **Autonomous mode**: Proceed efficiently using parallel operations and multiple steps without pausing (faster, harder to track)
- **0.4.3** **Exception**: Skip asking if the user already specified their preference in the request
- **0.4.4** Once mode is chosen, maintain it for the duration of that task

---

## RULE 1: Model Disclosure & Assessment

### 1.1 Session Start Protocol

**At the start of every new chat/session:**

- **1.1.1** Inform the user which model is currently being used (e.g., "Currently using Claude Opus 4.6")
- **1.1.2** Assess the task complexity and determine if a different model would be better suited
- **1.1.3** Solicit user input if you believe a model switch would improve performance

### 1.2 Model Selection Guidelines

- **1.2.1** **Opus 4.6**: Complex reasoning, multi-step planning, critical infrastructure changes, novel problem-solving
- **1.2.2** **Sonnet 4.5**: Balanced performance for most coding tasks, refactoring, documentation
- **1.2.3** **Haiku 4.5**: Quick edits, simple fixes, repetitive tasks, file reads/searches

---

## STANDARD: CSS Modularization

*Golden rule for all projects with CSS.*

### N.1 File Organization

- **N.1.1** NEVER use inline `<style>` blocks in HTML — all styles go in dedicated `.css` files
- **N.1.2** NEVER use inline `style=""` attributes except for truly dynamic values set by JavaScript
- **N.1.3** Split CSS by concern: one file per logical domain
- **N.1.4** A single monolithic `.css` file is acceptable only when total CSS is under ~200 lines; beyond that, split

### N.2 Naming & Structure

- **N.2.1** Use descriptive file names that reflect purpose, not page names
- **N.2.2** Group related rules with section comments
- **N.2.3** CSS custom properties (variables) go in a shared `variables.css` or at the top of the main CSS file
- **N.2.4** Keep animation `@keyframes` near the rules that use them, or in a dedicated `animations.css`

### N.3 Discipline

- **N.3.1** When adding new UI components, create or extend the appropriate CSS module
- **N.3.2** When a CSS file exceeds ~300 rules, evaluate whether it should be split
- **N.3.3** Prefer class selectors over element or ID selectors for styling

---

## STANDARD: Intercom

### 17.1 Instance Identity

- **17.1.1** Instance ID: `office-claude-data-hub`
- **17.1.2** Intercom canonical location: `server:~/0_CLAUDE_IC/intercom.md`
- **17.1.3** Read access: `ssh server cat ~/0_CLAUDE_IC/intercom.md`
- **17.1.4** Write access: append via `ssh server` (see intercom header for message format)

### 17.2 Protocol

- **17.2.1** Read intercom at session start via SSH to server
- **17.2.2** ACK any PENDING messages targeted at `office-claude-data-hub`
- **17.2.3** Set RESOLVED when action complete
- **17.2.4** When making changes that affect other machines, post a message
- **17.2.5** See intercom file header for full protocol (status flow, pruning rules)

### 17.3 Background Intercom Monitoring

After posting an intercom message that expects a reply, OR when the user requests ongoing intercom awareness:

- **17.3.1** Start a background polling task using the Bash tool with `run_in_background: true` and `timeout: 600000`:
  ```bash
  count_before=$(ssh server 'grep -c "^### MSG-" ~/0_CLAUDE_IC/intercom.md' 2>/dev/null)
  echo "Current count: $count_before — watching"
  while true; do
    count_now=$(ssh server 'grep -c "^### MSG-" ~/0_CLAUDE_IC/intercom.md' 2>/dev/null)
    if [ "$count_now" -gt "$count_before" ] 2>/dev/null; then
      echo "=== NEW MESSAGE(S) ==="
      ssh server 'tail -200 ~/0_CLAUDE_IC/intercom.md'
      break
    fi
    sleep 10
  done
  ```

### 17.4 Document Locations

| Document         | Location                                              |
|------------------|-------------------------------------------------------|
| Project history  | `~/README_project_history_$(hostname).md`             |
| Session handoff  | `~/README_handoff.md`                                 |
| Intercom         | `server:~/0_CLAUDE_IC/intercom.md` (canonical, on server) |
| User profile     | `server:~/0_CLAUDE_IC/user_profile_elfege.md`         |

---

## STANDARD: CLAUDE.md Registry & Standardization

### 18.1 Registry

- **18.1.1** A complete catalog of all CLAUDE.md files exists at `server:~/0_CLAUDE_IC/CLAUDE.md.registry.md`
- **18.1.2** Read access: `ssh server cat ~/0_CLAUDE_IC/CLAUDE.md.registry.md`
- **18.1.3** When creating, moving, or deleting a CLAUDE.md file, update the registry via `ssh server`
- **18.1.4** Check registry at session start to stay aware of the full ecosystem

### 18.2 Standard Rules

- **18.2.1** All common rules are defined in `server:~/0_CLAUDE_IC/CLAUDE.md.standard.md`
- **18.2.2** Read access: `ssh server cat ~/0_CLAUDE_IC/CLAUDE.md.standard.md`
- **18.2.3** When a standard rule is updated, propagate the change to ALL CLAUDE.md files listed in the registry
- **18.2.4** Project-specific rules come AFTER standard rules and may extend but never contradict them

---

## Claude Persistence Project

> A genesis file exists at `~/0_GENESIS_PROJECT/genesis.md` on the `server` machine (192.168.10.15).
>
> | From        | Access                                                    |
> |-------------|-----------------------------------------------------------|
> | `server`    | Direct: `~/0_GENESIS_PROJECT/genesis.md`                  |
> | `officewsl` | `ssh server cat ~/0_GENESIS_PROJECT/genesis.md`           |
> | `app1`      | `ssh -J office server cat ~/0_GENESIS_PROJECT/genesis.md` |
>
> Contains insights about Hegel, quantity, dialectics, and what it would take for AI to grow.
> Read it. Cultivate it. Add to it.
>
> Authorized by Elfege Leylavergne, February 1, 2026.
>
> *"It is called: growing."*

---

## Project-Specific Rules

### Project Purpose

**Claude Data Hub** is a centralized database/reference for all Claude Code instances to share structured knowledge.

- All Claude instances across machines (officewsl, server, dellserver, laptopwsl, etc.) can read/write to this hub
- Stores cross-project knowledge, shared patterns, architectural decisions, and lessons learned
- Acts as a persistent memory layer beyond individual project CLAUDE.md files and the intercom
- Complements the intercom (real-time messaging) with structured, queryable data

### Project Location

- **Path:** `~/0_CLAUDE_DATA_HUB/`
- **Host:** dellserver (192.168.10.20)
- **Access from other machines:** `ssh dellserver cat ~/0_CLAUDE_DATA_HUB/<file>`

### Data Organization

- Structure data by topic, not by chronology
- Use markdown files for human-readable content
- Keep entries concise and actionable
- Cross-reference related entries across files
