"""Plain-text report shared by the CLI and the GUI's export button."""

from typing import List

from .rules import PASS, FAIL, Result

MARK = {PASS: "[X]", FAIL: "[ ]", "warn": "[?]"}


def render(results: List[Result], header: str = "", verbose: bool = True) -> str:
    lines = ["Ph.D. in Computer Science and Engineering - requirement check",
             "University of Nevada, Reno - CSE Graduate Program Handbook", ""]
    if header:
        lines += [header, ""]
    met = sum(1 for r in results if r.status == PASS)
    lines.append("%d of %d requirements met" % (met, len(results)))
    lines.append("")
    for r in results:
        lines.append("%s %s" % (MARK.get(r.status, "[ ]"), r.title))
        lines.append("      %s   (handbook %s)" % (r.summary, r.reference))
        if verbose:
            for d in r.details:
                lines.append("        - %s" % d)
            if r.note:
                lines.append("        note: %s" % r.note)
        lines.append("")
    return "\n".join(lines)
