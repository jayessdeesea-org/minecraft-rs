"""Posts an agent's structured output to its issue or pull request, and sets the labels that follow.

The agents never write to GitHub themselves: they return JSON (OUT), and this step posts it with the
job's own token. Text is passed to gh as a file, never through a shell, so nothing in it can run.

Usage: post_result.py <spec-review|design|build|review|adversary|fix>
Env: OUT (the action's structured_output), GITHUB_REPOSITORY, GH_TOKEN, and ISSUE or PR.
Exits non-zero when the result means the check should fail, or the agent returned nothing.
"""

import json
import os
import subprocess
import sys
import tempfile

REPO = os.environ["GITHUB_REPOSITORY"]
RUN_URL = os.environ.get("RUN_URL", "")


def gh(*args):
    subprocess.run(["gh", *args, "-R", REPO], check=True)


def comment(kind, number, body):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write(body)
    gh(kind, "comment", str(number), "--body-file", f.name)


def labels(number, add=(), remove=()):
    args = ["issue", "edit", str(number)]
    for label in add:
        args += ["--add-label", label]
    for label in remove:
        args += ["--remove-label", label]
    if add or remove:
        gh(*args)


def result():
    raw = os.environ.get("OUT", "").strip()
    return json.loads(raw) if raw else None


def spec_review(out, issue):
    if out is None:
        comment("issue", issue, "The spec review returned nothing. Its run: " + RUN_URL)
        return 1
    if out["verdict"] == "ready":
        add = ["spec-ok"] + (["design-required"] if out["needs_design"] else [])
        head = "**Spec review: ready.**"
        if out["needs_design"]:
            head += (
                " It touches shared state or a multi-actor workflow, so it needs a design first:"
                " label it `needs-design`."
            )
        else:
            head += " Label it `ready` to build it."
        remove = ["needs-decision"] + ([] if out["needs_design"] else ["design-required"])
        labels(issue, add=add, remove=remove)
    else:
        head = "**Spec review: not ready yet.** Edit the issue and the review runs again."
        labels(issue, add=["needs-decision"], remove=["spec-ok"])
    comment("issue", issue, f"{head}\n\n{out['comment']}")
    return 0


def design(out, issue):
    if out is None:
        comment("issue", issue, "The design run returned nothing. Its run: " + RUN_URL)
        labels(issue, add=["needs-decision"], remove=["needs-design"])
        return 1
    body = "## Design\n\n" + out["design"]
    if out["questions"]:
        body += "\n\n## Decisions for the operator\n\n" + "\n".join(
            f"{i}. {q}" for i, q in enumerate(out["questions"], 1)
        )
        body += "\n\nAnswer in a comment, then label `ready` to build it."
        labels(issue, add=["needs-decision", "design-proposed"], remove=["needs-design"])
    else:
        body += "\n\nLabel `ready` to build it as designed."
        labels(issue, add=["design-proposed"], remove=["needs-design"])
    comment("issue", issue, body)
    return 0


def build(out, issue):
    if out is None:
        comment("issue", issue, "The build run ended without a result. Its run: " + RUN_URL)
        labels(issue, add=["needs-decision"], remove=["agent-working"])
        return 1
    if out["status"] == "blocked":
        comment("issue", issue, "**Build blocked on a decision.**\n\n" + out.get("question", out["summary"]))
        labels(issue, add=["needs-decision"], remove=["agent-working"])
        return 0
    pr = out.get("pr_number")
    body = f"**Built: #{pr}.**\n\n{out['summary']}" if pr else out["summary"]
    if out.get("disputed"):
        body += "\n\nFindings not acted on:\n" + "\n".join(f"- {d}" for d in out["disputed"])
    comment("issue", issue, body)
    labels(issue, remove=["agent-working"])
    return 0


def review(out, pr):
    if out is None:
        comment("pr", pr, "The review returned nothing, so the `review` check fails. Its run: " + RUN_URL)
        return 1
    body = f"## Review: {out['verdict']}\n\n{out['summary']}"
    for i, f in enumerate(out.get("findings", []), 1):
        body += (
            f"\n\n### Finding {i}: {f['claim']}\n"
            f"- **Where:** `{f['location']}`\n- **Input:** {f['input']}\n"
            f"- **Expected:** {f['expected']}\n- **Actual:** {f['actual']}"
        )
    comment("pr", pr, body)
    return 0 if out["verdict"] == "pass" else 1


def adversary(out, pr):
    if out is None:
        comment("pr", pr, "The adversary returned nothing, so the `adversary` check fails. Its run: " + RUN_URL)
        return 1
    body = f"## Adversary: {out['verdict']}\n\n{out['summary']}"
    for i, f in enumerate(out.get("findings", []), 1):
        body += (
            f"\n\n### Failing test {i}: {f['rule']}\nIn `{f['test_file']}`:\n\n"
            f"```rust\n{f['test_code']}\n```\n\nIt printed:\n\n```\n{f['observed']}\n```"
        )
    if out.get("kept"):
        body += "\n\n<details><summary>Passing tests worth keeping</summary>\n"
        for k in out["kept"]:
            body += f"\n`{k['test_file']}`:\n\n```rust\n{k['test_code']}\n```\n"
        body += "\n</details>"
    if out.get("questions"):
        body += "\n\n### For the operator (no rule to judge by)\n" + "\n".join(f"- {q}" for q in out["questions"])
    comment("pr", pr, body)
    return 0 if out["verdict"] == "pass" else 1


def fix(out, pr):
    if out is None:
        comment("pr", pr, "The fix round ended without a result. Its run: " + RUN_URL)
        return 1
    body = f"## Fix round: {out['status']}\n\n{out['summary']}"
    if out.get("disputed"):
        body += "\n\nFindings not acted on, for the operator:\n" + "\n".join(f"- {d}" for d in out["disputed"])
    if out["status"] == "blocked":
        body += "\n\n**Blocked on a decision:** " + out.get("question", "")
    comment("pr", pr, body)
    return 0


def main():
    mode = sys.argv[1]
    out = result()
    if mode in ("review", "adversary", "fix"):
        return {"review": review, "adversary": adversary, "fix": fix}[mode](out, int(os.environ["PR"]))
    handler = {"spec-review": spec_review, "design": design, "build": build}[mode]
    return handler(out, int(os.environ["ISSUE"]))


if __name__ == "__main__":
    sys.exit(main())
