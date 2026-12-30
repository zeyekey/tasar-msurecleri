"""Read the saved test evidence, so the report and slides never carry typed-in counts."""
import re
from collections import Counter
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"


def recorded_tests():
    """Parse the archived full run (docs/test-run.txt).

    Returns:
        Passed tests per file, coverage rows, coverage totals, total passed, environment line.

    Raises:
        ValueError: If the run contains a failure or the counts do not add up.
    """
    source = (DOCS / "test-run.txt").read_text(encoding="utf-8")
    passed = Counter(re.findall(r"^tests/(test_\w+)\.py::.* PASSED", source, re.M))
    cov = re.findall(r"^deadline_engine/(\S+\.py)\s+(\d+)\s+(\d+)\s+(\d+)%", source, re.M)
    total = re.search(r"^TOTAL\s+(\d+)\s+(\d+)\s+(\d+)%", source, re.M)
    summary = re.search(r"^=+ (\d+) passed.* in ", source, re.M)
    if (not total or not cov or not summary or re.search(r"\b(FAILED|ERROR|SKIPPED)\b", source)
            or sum(passed.values()) != int(summary[1])):
        raise ValueError("docs/test-run.txt eksik veya hatalı test içeriyor. Tam paketi yeniden çalıştırın.")
    return dict(passed), cov, total.groups(), int(summary[1]), source.splitlines()[0].lstrip("# ")
