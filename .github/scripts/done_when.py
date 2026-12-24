"""The `done-when` check: every Done-when line a pull request takes on is proven by a test that exists.

A pull request names its issue as `Closes #N` (it takes on every Done-when line) or `Part of #N` (only
the lines it lists), or says `No issue` (a small change that proves nothing). Its `## Done when` section has one line per number: `N. proven: `<test>``, the test
as `cargo test -- --list` prints it. The check fails on a number with no proof, a proof naming a test
that doesn't exist, or a number the issue doesn't have. That the tests pass is CI's check, not this one.

Run in CI with PR, GITHUB_REPOSITORY and GH_TOKEN set; `python3 done_when.py --self-test` runs its rows.
"""

import json
import os
import re
import subprocess
import sys

NO_ISSUE = re.compile(r"^\s*no issue\b", re.IGNORECASE | re.MULTILINE)
LINK = re.compile(r"^\s*(closes|fixes|resolves|part of)\s+#(\d+)\b", re.IGNORECASE | re.MULTILINE)
UNLINKED = "The pull request names no issue: start its body with `Closes #N`, `Part of #N` or `No issue`."
NUMBERED = re.compile(r"^(\d+)[.)]\s+\S")
PROOF = re.compile(r"^(\d+)[.)]\s+proven:\s*`([^`]+)`")


def section(markdown, title):
    """The lines under a `#`-heading named title (any level), up to the next heading."""
    lines, inside = [], False
    for line in markdown.splitlines():
        heading = re.match(r"^\s*#{1,6}\s+(.*?)\s*$", line)
        if heading:
            inside = heading.group(1).strip().lower() == title.lower()
            continue
        if inside:
            lines.append(line)
    return lines


def linked_issue(pr_body):
    """(issue number, whether the pull request closes it), or None."""
    m = LINK.search(pr_body)
    if not m:
        return None
    return int(m.group(2)), m.group(1).lower() != "part of"


def done_when_numbers(issue_body):
    return {int(m.group(1)) for line in section(issue_body, "Done when") if (m := NUMBERED.match(line))}


def proofs(pr_body):
    """{number: test path} for each `N. proven: `test`` line; listed: every number the section names."""
    found, listed = {}, set()
    for line in section(pr_body, "Done when"):
        if m := NUMBERED.match(line):
            listed.add(int(m.group(1)))
        if m := PROOF.match(line):
            found[int(m.group(1))] = m.group(2).strip()
    return found, listed


def test_exists(path, tests):
    return any(t == path or t.endswith("::" + path) for t in tests)


def judge(pr_body, issue_body, tests):
    """The problems that fail the check; empty when it passes."""
    link = linked_issue(pr_body)
    if link is None:
        return [] if NO_ISSUE.search(pr_body) else [UNLINKED]
    _, closes = link
    wanted = done_when_numbers(issue_body)
    if not wanted:
        return ["The issue has no numbered `Done when` list to prove."]
    proven, listed = proofs(pr_body)
    problems = []
    required = wanted if closes else listed
    if not closes and not listed:
        problems.append("`Part of` lists no Done-when line: name the lines this pull request proves.")
    for n in sorted(listed - wanted):
        problems.append(f"Line {n} isn't in the issue's Done-when list.")
    for n in sorted(required - set(proven)):
        problems.append(f"Done-when line {n} has no `proven:` test.")
    for n, path in sorted(proven.items()):
        if not test_exists(path, tests):
            problems.append(f"Done-when line {n} names `{path}`, which `cargo test -- --list` doesn't list.")
    return problems


def listed_tests():
    out = subprocess.run(
        ["cargo", "test", "--workspace", "--quiet", "--", "--list", "--format", "terse"],
        check=True, capture_output=True, text=True,
    ).stdout
    return {line.rsplit(": ", 1)[0] for line in out.splitlines() if line.endswith(": test")}


def gh_json(*args):
    out = subprocess.run(["gh", *args, "-R", os.environ["GITHUB_REPOSITORY"]], check=True,
                         capture_output=True, text=True).stdout
    return json.loads(out)


def main():
    pr_body = gh_json("pr", "view", os.environ["PR"], "--json", "body")["body"] or ""
    link = linked_issue(pr_body)
    issue_body = gh_json("issue", "view", str(link[0]), "--json", "body")["body"] or "" if link else ""
    problems = judge(pr_body, issue_body, listed_tests())
    report = "\n".join(f"- {p}" for p in problems) or (
        "Every Done-when line is proven by a test that exists." if link else "No issue, so nothing to prove.")
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a") as f:
            f.write("## Done when\n\n" + report + "\n")
    return 1 if problems else 0


def self_test():
    issue = "### Why\n\nx\n\n### Done when\n\n1. a\n2. b\n\n### Notes\n\n3. not this"
    tests = {"varint::tests::round_trip", "varint::tests::too_long"}
    closes_all = "Closes #4\n\n## Done when\n1. proven: `tests::round_trip`\n2. proven: `varint::tests::too_long`"
    rows = [
        (closes_all, []),
        ("Closes #4\n\n## Done when\n1. proven: `tests::round_trip`", ["Done-when line 2 has no `proven:` test."]),
        ("Part of #4\n\n## Done when\n2. proven: `tests::too_long`", []),
        ("Part of #4\n\n## Done when\n", ["`Part of` lists no Done-when line: name the lines this pull request proves."]),
        ("Closes #4\n\n## Done when\n1. proven: `round`\n2. proven: `tests::too_long`",
         ["Done-when line 1 names `round`, which `cargo test -- --list` doesn't list."]),
        ("Part of #4\n\n## Done when\n3. proven: `tests::too_long`",
         ["Line 3 isn't in the issue's Done-when list."]),
        ("No link here", [UNLINKED]),
        ("Closes #\n\n## What changed", [UNLINKED]),
        ("No issue: a typo", []),
        ("No issue\n\nCloses #4", ["Done-when line 1 has no `proven:` test.", "Done-when line 2 has no `proven:` test."]),
        ("Closes #4\n\n## Done when\n1. not proven: later\n2. proven: `tests::too_long`",
         ["Done-when line 1 has no `proven:` test."]),
    ]
    failed = 0
    for pr, want in rows:
        got = judge(pr, issue, tests)
        if got != want:
            failed += 1
            print(f"FAIL\n  pr: {pr!r}\n  want: {want}\n  got:  {got}")
    assert judge(closes_all, "no list", tests) == ["The issue has no numbered `Done when` list to prove."]
    nested = "### Done when\n\n1. a\n   1. a detail, not a line\n2. b"
    assert done_when_numbers(nested) == {1, 2}, done_when_numbers(nested)
    print(f"{len(rows) - failed}/{len(rows)} rows pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main())
