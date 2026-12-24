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

A loop: work on the code, check it in, see that it works together.

| Step | What happens | Gate |
|---|---|---|
| 1. **Say what** | An issue (Feature form: Why, Done when, In the field) for a change of behaviour; a small change needs none. The `spec-review` agent pushes back on unclear words; label the issue `needs-design` for a `design` agent's proposal | The operator agrees with it |
| 2. **Work** | On a branch: the test or `sim` scenario for each Done-when line first, then the code | `cargo fmt --all`, `cargo clippy --workspace --all-targets -- -D warnings` and `cargo test --workspace` pass locally |
| 3. **Check in** | Push and open a pull request, its body starting `Closes #N`, `Part of #N` or `No issue` | `ci` builds and tests the whole workspace; `review` is an agent that didn't write the change, looking for the input that breaks it; `done-when` is a script checking that each Done-when line names a test that exists |
| 4. **Merge** | The operator reads the review and queues it | The merge queue runs `ci` again on top of the latest `main`, so changes are tested together before they land |
| 5. **Broken or wrong** | A failure becomes a test or `sim` scenario, then back to step 2 | |

Agents on GitHub only read and report: they hold a read-only token and never run project code,
because the Claude token is on their machine. Project code runs in `ci` and `done-when`, which have no
secrets. An agent sees an issue or pull request only through `.agent-context/`, which drops everyone's
words but the operator's and this repository's workflows'. `review` and `done-when` fail any pull
request that isn't the operator's from this repository. The agents' instructions are in
`.github/agents/`, read from the base branch. Each run's estimated cost is in its job summary.

GitHub runs a pull request's workflows as the pull request has them, so the operator reads any change
under `.github/` line by line before merging.

Claude never queues or merges a pull request unless the operator says so for that one. Nothing pushes
`main` directly; the repository's ruleset enforces it.
