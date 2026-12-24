"""Posts an agent's structured output to its issue or pull request, and sets the labels that follow.

The agents never write to GitHub themselves: they return JSON (OUT), and this step posts it with the
job's own token. Text is passed to gh as a file, never through a shell, so nothing in it can run.

Usage: post_result.py <spec-review|design|review>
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
            head += " It can be worked on."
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
        body += "\n\nAnswer in a comment before work starts."
        labels(issue, add=["needs-decision", "design-proposed"], remove=["needs-design"])
    else:
        body += "\n\nNothing here needs a decision; work can start if you agree with it."
        labels(issue, add=["design-proposed"], remove=["needs-design"])
    comment("issue", issue, body)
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


def main():
    mode, out = sys.argv[1], result()
    if mode == "review":
        return review(out, int(os.environ["PR"]))
    return {"spec-review": spec_review, "design": design}[mode](out, int(os.environ["ISSUE"]))


if __name__ == "__main__":
    sys.exit(main())
