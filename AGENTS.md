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

Each step is a separate agent run on a fresh GitHub-hosted VM, shown only what its role needs. Their
instructions are in `.github/agents/`, and are always read from `main`, never from the pull request
being checked.

| Step | Starts when | Who | Gate |
|---|---|---|---|
| 1. **Spec review** | The operator opens or edits an issue (Feature form: Why, Done when, In the field) | `spec-review` agent: the definition of ready, and whether a design is needed | Labels `spec-ok`, or `needs-decision` with what to fix |
| 2. **Design**, when the spec review says so or the operator asks | The operator labels `needs-design` | `design` agent: types and who owns state, pure decisions and their rows, `sim` scenario, a TLA+ spec for a multi-actor workflow, the pull requests, the operator's decisions | The operator approves by labelling `ready` |
| 3. **Build** | The operator labels `ready` (refused without `spec-ok`, or without a design when one is required) | `build` agent: the tests for each Done-when line first, then the code; opens a pull request | `ci` |
| 4. **Review** | Every push to an agent's pull request | `review` agent, shown the issue, the body and the diff: the input that breaks a claim | Required check `review` |
| 5. **Adversary** | Every push | `adversary` agent: tests that hunt for inputs breaking a Done-when line or a rule; never pushes | Required check `adversary` |
| 6. **Done when** | Every push | A script: each Done-when line the pull request takes on names a test that exists | Required check `done-when` |
| 7. **Fix rounds** | Review, adversary or done-when fails | `build` agent again, on the same branch | Two rounds at most; then the issue goes back to design |
| 8. **Merge** | All checks green | The operator reads the summary and the review, and queues it | The merge queue tests it on the latest `main` |

`.github/workflows/issue-agents.yml` runs steps 1-3, `pr-agents.yml` steps 4, 5 and 7, `done-when.yml`
step 6, and `ci.yml` is CI. Only the operator starts an agent, and an agent sees an issue or pull request
only through `.agent-context/`, which keeps the operator's words and this repository's workflows'
comments and drops everyone else's. Only the operator's and the Claude app's pull requests from this
repository are checked; any other fails review. Agents that read pull request code hold a read-only
token; only build and fix can push. Each run's estimated cost is in its job summary.

GitHub runs a pull request's workflows as the pull request has them, so the operator reads any change
under `.github/` line by line before merging; agents can't edit there.

An agent never merges, never labels its own issue `ready`, and asks the operator - in a comment on the
issue - only what changes what gets built. Nothing pushes `main` directly; the repository's ruleset
enforces it.
