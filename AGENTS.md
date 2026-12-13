# minecraft-rs - project conventions

Loaded on every interaction, so it holds only the objective, the rules every change needs, and how a
change is made.

## Objective

A Minecraft Java Edition client built from scratch - protocol implemented ourselves, no Minecraft client
or server libraries - that hosts a fleet of bots that works: a force that sustains itself and carries
out the operator's missions. It is organised and talks as an infantry platoon does (mission command,
WILCO/CANTCO, SITREP, OPORD/FRAGO).

- **Operator:** the one place judgement is needed. Talks to a model, which turns their words into
  missions and answers from the registers; the model gives no order of its own.
- **Platoon leader** and **squad leaders:** roles, not entities. Decide by standing rules, no model.
- **Soldier:** a player bot with its own connection. Executes its squad leader's orders. Never calls a model.

This is a rewrite of [jayessdeesea/minecraft](https://github.com/jayessdeesea/minecraft) (Java), which
is kept as the reference for how the force behaves. Read it for behaviour, not for structure.

## Crates

| Crate | Holds | May depend on |
|---|---|---|
| `protocol` | The wire protocol, one pinned version, offline mode | nothing in the workspace |
| `world` | Blocks, items, chunks and the server's rules, as data | nothing in the workspace |
| `connection` | The trait a soldier talks to a server through | `world` |
| `sim` | An in-memory server with a deterministic clock, implementing `connection` | `world`, `connection` |
| `soldier` | Routines that act, then wait for the server's answer | `world`, `connection` |
| `command` | Platoon and squad leaders' pure decisions | `world` |
| `ai` | Model calls behind a provider-neutral trait | nothing in the workspace |
| `garrison` | The binary that wires them together | all of the above but `sim` |

The dependency column is the architecture. A crate declares a dependency only once its code uses it
(cargo warns on an unused one), and only one in its row; a change that needs an edge not in the table
changes the table in the same pull request, or doesn't happen.

## Rules every change needs

- **Soldiers run plain code every tick; models think on slower clocks.** Never a model call in a
  soldier's loop.
- **Functional core, imperative shell.** Decisions are pure functions over value types; a routine acts,
  then waits for the server's confirming answer, never for time.
- **A behaviour is proven in `sim` first.** A failure met live becomes a simulation scenario - the world
  that caused it and the outcome the squad should reach - before it is fixed.
- **No fallbacks: fail loud, per request.** A tick that fails is logged and counted, and the next one runs.
- **No mutable global state.** State lives in values passed in, so tests run in parallel.
- **Work is named.** State about work hangs off its mission and step, never "the" ground or "the" mine.
- **A retry changes something:** wait longer, try another target or means, ask for help, or give up and
  say so - never the same try again.
- **A comment is the rule and its reason.** History is git's.
- **Standard formats through standard libraries**, never hand-built strings.
- **No `unsafe`.** The workspace forbids it.

## How a change is made

1. **An issue** describes the change in plain English, with the Feature form: Why, Done when, In the field.
2. **The operator labels it.** `needs-design` asks for a design first, posted as a comment on the issue;
   `ready` means build it.
3. **An agent builds it** on a branch of its own and opens a pull request that says `Closes #<issue>`,
   with the tests or simulations that prove each Done-when line. It runs as `.github/workflows/agent.yml`
   on the operator's self-hosted runner (`ops/runner/install.sh`), the only workflow allowed there; a
   label added by anyone but the operator starts nothing.
4. **CI** (`.github/workflows/ci.yml`) runs fmt, clippy and the tests on GitHub's runners.
5. **The merge queue** tests the pull request on top of everything ahead of it and merges it. Nothing
   pushes `main` directly; the repository's ruleset enforces it.

An agent never merges, never labels its own issue `ready`, and asks the operator - in a comment on the
issue - only what changes what gets built.
