#!/usr/bin/env python3
"""Compare aggregate L1 line and function coverage from two LCOV reports."""

import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CoverageTotals:
    lines_hit: int
    lines_found: int
    functions_hit: int
    functions_found: int


def read_totals(path: Path) -> CoverageTotals:
    counts = {"LH": 0, "LF": 0, "FNH": 0, "FNF": 0}
    found = set()

    with path.open(encoding="utf-8") as report:
        for line_number, raw_line in enumerate(report, start=1):
            line = raw_line.rstrip("\r\n")
            for key in counts:
                prefix = f"{key}:"
                if line.startswith(prefix):
                    try:
                        value = int(line[len(prefix):])
                    except ValueError as error:
                        raise ValueError(
                            f"{path}:{line_number}: invalid {key} count"
                        ) from error
                    if value < 0:
                        raise ValueError(
                            f"{path}:{line_number}: negative {key} count"
                        )
                    counts[key] += value
                    found.add(key)
                    break

    missing = set(counts) - found
    if missing:
        raise ValueError(f"{path}: missing LCOV counts: {', '.join(sorted(missing))}")
    if counts["LF"] == 0 or counts["FNF"] == 0:
        raise ValueError(f"{path}: line and function totals must be non-zero")
    if counts["LH"] > counts["LF"] or counts["FNH"] > counts["FNF"]:
        raise ValueError(f"{path}: hit counts exceed total counts")

    return CoverageTotals(
        lines_hit=counts["LH"],
        lines_found=counts["LF"],
        functions_hit=counts["FNH"],
        functions_found=counts["FNF"],
    )


def _regressed(
    candidate_hit: int,
    candidate_total: int,
    baseline_hit: int,
    baseline_total: int,
) -> bool:
    return candidate_hit * baseline_total < baseline_hit * candidate_total


def compare_coverage(
    baseline: CoverageTotals, candidate: CoverageTotals
) -> list[str]:
    regressions = []
    if _regressed(
        candidate.lines_hit, candidate.lines_found,
        baseline.lines_hit, baseline.lines_found,
    ):
        regressions.append("line coverage")
    if _regressed(
        candidate.functions_hit, candidate.functions_found,
        baseline.functions_hit, baseline.functions_found,
    ):
        regressions.append("function coverage")
    return regressions


def _format_metric(label: str, hit: int, total: int) -> str:
    return f"{label}: {100 * hit / total:.2f}% ({hit}/{total})"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail if candidate L1 coverage is below base-branch coverage."
    )
    parser.add_argument("baseline", type=Path, help="LCOV report from the base branch")
    parser.add_argument("candidate", type=Path, help="LCOV report from the PR merge commit")
    args = parser.parse_args()

    try:
        baseline = read_totals(args.baseline)
        candidate = read_totals(args.candidate)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(_format_metric(
        "Baseline line coverage", baseline.lines_hit, baseline.lines_found
    ))
    print(_format_metric(
        "Candidate line coverage", candidate.lines_hit, candidate.lines_found
    ))
    print(_format_metric(
        "Baseline function coverage",
        baseline.functions_hit,
        baseline.functions_found,
    ))
    print(_format_metric(
        "Candidate function coverage",
        candidate.functions_hit,
        candidate.functions_found,
    ))

    regressions = compare_coverage(baseline, candidate)
    if regressions:
        print(
            "ERROR: candidate coverage is below the base branch for "
            + " and ".join(regressions)
        )
        return 1

    print("PASS: line and function coverage did not regress.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
