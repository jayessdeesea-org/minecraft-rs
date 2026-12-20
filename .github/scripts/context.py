"""Writes what an agent may read about its issue or pull request to .agent-context/context.md.

The agents get no GitHub read access of their own: on a public repository anyone can comment, and a
comment is text that could steer a model. So this step gathers the issue or pull request with the
job's token and keeps only what the operator wrote and what this repository's workflows posted
(github-actions[bot]: the spec review, the design, review and adversary findings).

Usage: context.py issue <n> | context.py pr <n>
Env: GITHUB_REPOSITORY, GH_TOKEN, OPERATOR.
"""

import json
import os
import re
import subprocess
import sys

REPO = os.environ["GITHUB_REPOSITORY"]
TRUSTED = {os.environ["OPERATOR"], "github-actions[bot]", "github-actions"}
OUT_DIR = ".agent-context"


def gh(*args):
    return subprocess.run(["gh", *args, "-R", REPO], check=True, capture_output=True, text=True).stdout


def comments(kind, number):
    data = json.loads(gh(kind, "view", str(number), "--json", "comments"))
    kept = [c for c in data["comments"] if c["author"]["login"] in TRUSTED]
    return "\n\n".join(f"### Comment by {c['author']['login']}\n\n{c['body']}" for c in kept) or "(none)"


def issue_section(number):
    data = json.loads(gh("issue", "view", str(number), "--json", "title,body,author,labels"))
    if data["author"]["login"] != os.environ["OPERATOR"]:
        sys.exit(f"Issue #{number} wasn't written by the operator; its text isn't given to an agent.")
    labels = ", ".join(l["name"] for l in data["labels"]) or "(none)"
    return (
        f"# Issue #{number}: {data['title']}\n\nLabels: {labels}\n\n{data['body']}\n\n"
        f"## Comments on the issue (the operator's and this repository's workflows' only)\n\n"
        f"{comments('issue', number)}\n"
    )


def pr_section(number):
    data = json.loads(gh("pr", "view", str(number), "--json", "title,body,author,baseRefName,headRefName"))
    text = (
        f"# Pull request #{number}: {data['title']}\n\n"
        f"Branch `{data['headRefName']}` into `{data['baseRefName']}`, by {data['author']['login']}.\n\n"
        f"## Its body\n\n{data['body']}\n\n"
        f"## Comments on the pull request (the operator's and this repository's workflows' only)\n\n"
        f"{comments('pr', number)}\n"
    )
    link = re.search(r"^\s*(?:closes|fixes|resolves|part of)\s+#(\d+)\b", data["body"] or "", re.I | re.M)
    if link:
        text += "\n" + issue_section(int(link.group(1)))
    diff = gh("pr", "diff", str(number))
    with open(os.path.join(OUT_DIR, "diff.patch"), "w") as f:
        f.write(diff)
    return text + "\n# The diff\n\nIn `.agent-context/diff.patch`.\n"


def main():
    kind, number = sys.argv[1], int(sys.argv[2])
    os.makedirs(OUT_DIR, exist_ok=True)
    text = issue_section(number) if kind == "issue" else pr_section(number)
    with open(os.path.join(OUT_DIR, "context.md"), "w") as f:
        f.write(text)
    print(f"Wrote {OUT_DIR}/context.md ({len(text)} characters)")


if __name__ == "__main__":
    main()
