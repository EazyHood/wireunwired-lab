"""Produce exact issue sets, with an optional separate record of row evidence."""
import argparse
import json
import sys
from pathlib import Path


class InvalidReport(ValueError):
    """The request does not satisfy the case schema."""


def inspect_case(case):
    if not isinstance(case, dict) or not isinstance(case.get("case_id"), str) or not case["case_id"].strip():
        raise InvalidReport("Expected a nonempty case_id string")
    rows = case.get("rows")
    if not isinstance(rows, list):
        raise InvalidReport("Each case requires a rows array")

    findings = {}
    seen = {}

    def mark(label, row):
        findings.setdefault(label, set()).add(row)

    for index, item in enumerate(rows, 1):
        if not isinstance(item, dict) or any(k not in item for k in ("refs", "mpn", "quantity")):
            raise InvalidReport(f"Missing fields in row {index}")
        if not isinstance(item["refs"], str) or not isinstance(item["mpn"], str):
            raise InvalidReport(f"Non-string reference or part number in row {index}")
        qty = item["quantity"]
        if type(qty) is not int:
            raise InvalidReport(f"Quantity must be a JSON integer in row {index}")
        references = [r.strip() for r in item["refs"].split(",") if r.strip()]
        if not references:
            mark("missing_reference", index)
        if qty <= 0:
            mark("invalid_quantity", index)
        if qty != len(references):
            mark("quantity_mismatch", index)
        if not item["mpn"].strip():
            mark("missing_mpn", index)
        # Repeat entries in one line still count toward the printed quantity.
        # Only collisions between different rows are duplicate_reference.
        for ref in dict.fromkeys(references):
            if ref in seen:
                mark("duplicate_reference", seen[ref])
                mark("duplicate_reference", index)
            else:
                seen[ref] = index
    return {k: sorted(v) for k, v in sorted(findings.items())}


def audit(data, *, explain=False):
    cases = data.get("cases") if isinstance(data, dict) else data
    if not isinstance(cases, list):
        raise InvalidReport("Expected cases array or object with a cases array")
    result = []
    ids = set()
    for case in cases:
        proof = inspect_case(case)
        name = case["case_id"]
        if name in ids:
            raise InvalidReport("Duplicate case_id")
        ids.add(name)
        item = {"case_id": name, "issues": list(proof)}
        if explain:
            item["rows_by_issue"] = proof
        result.append(item)
    return {"benchmark_answers": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default="-", help="UTF-8 JSON, or - for stdin")
    parser.add_argument("--explain", action="store_true", help="Add one-based row evidence for local review")
    args = parser.parse_args()
    try:
        source = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        answer = audit(json.loads(source.decode("utf-8-sig")), explain=args.explain)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Cannot audit report: {exc}\n")
    print(json.dumps(answer, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
