#!/usr/bin/env python3
"""Main script. Run examples:
    python3 check_requirements.py                              # GUI
    python3 check_requirements.py sample_courses.csv           # GUI, preloaded
    python3 check_requirements.py --cli sample_courses.csv     # text report
    python3 check_requirements.py --legacy                     # old tree GUI
"""

import argparse
import sys

from phd_check import model, report
from phd_check.rules import CheckConfig, PASS, evaluate

SEASON_MONTH = {"spring": 1, "summer": 6, "fall": 8, "winter": 12}


def run_cli(args) -> int:
    if not args.csv:
        print("--cli needs a CSV path", file=sys.stderr)
        return 2
    courses, problems = model.load_csv(args.csv)
    for problem in problems:
        print("warning: %s" % problem, file=sys.stderr)
    cfg = CheckConfig(
        grad_year=args.grad_year,
        grad_month=SEASON_MONTH.get((args.grad_season or "fall").lower(), 8),
        core_waived={"CS 677": args.waive_cs677, "CS 646": args.waive_cs646},
        transfer_from_completed_ms=not args.transfer_not_from_ms)
    results = evaluate(courses, cfg)
    print(report.render(results, "Transcript: %s" % args.csv, verbose=not args.brief))
    return 0 if all(r.status == PASS for r in results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", help="course list CSV")
    parser.add_argument("--cli", action="store_true", help="print a text report")
    parser.add_argument("--brief", action="store_true", help="hide per-course detail")
    parser.add_argument("--grad-year", type=int, help="expected graduation year")
    parser.add_argument("--grad-season", choices=["spring", "summer", "fall", "winter"],
                        help="expected graduation season")
    parser.add_argument("--waive-cs677", action="store_true",
                        help="CS 677 already taken at undergraduate level")
    parser.add_argument("--waive-cs646", action="store_true",
                        help="CS 646 already taken at undergraduate level")
    parser.add_argument("--transfer-not-from-ms", action="store_true",
                        help="transfer credits are not from a completed master's")
    parser.add_argument("--legacy", action="store_true",
                        help="open the old tree view instead of the board")
    args = parser.parse_args()
    if args.cli:
        return run_cli(args)
    if args.legacy:
        from phd_check.gui_legacy import main as gui_main
    else:
        from phd_check.gui import main as gui_main
    argv = [sys.argv[0]] + ([args.csv] if args.csv else [])
    return gui_main(argv)


if __name__ == "__main__":
    sys.exit(main())
