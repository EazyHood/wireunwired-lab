"""Inspect UTF-8 parts lists in the Python 3.12 human-review track."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import re
import sys

ALIASES = json.loads(Path(__file__).with_name("aliases.json").read_text(encoding="utf-8"))
FIELDS = {name: field for field, names in ALIASES.items() for name in names}
TOKEN = re.compile(r"[\s,;|]+")
QUANTITY = re.compile(r"0*[1-9][0-9]*")


def normalize(cell):
    return re.sub("[^a-z0-9]", "", cell.lower())


def records(text, delimiter):
    reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True,
                        skipinitialspace=True)
    for row in reader:
        if row:
            yield [s.strip() for s in row]


def locate_header(text):
    """Choose by recognized columns first, then width. Input order breaks ties."""
    options = []
    for sep in (",", ";", "\t"):
        stream = records(text, sep)
        try:
            header = next(stream)
        except (StopIteration, csv.Error):
            continue
        columns = {}
        for i, label in enumerate(header):
            field = FIELDS.get(normalize(label))
            if field:
                columns.setdefault(field, i)
        options.append((len(columns), len(header), columns, stream))
    if not options:
        if text.strip():
            raise ValueError("Could not parse a delimited header")
        return 0, {}, iter(())
    count, width, index, rest = max(options, key=lambda x: x[:2])
    if not count:
        raise ValueError("Header contains no recognized parts-list column")
    return width, index, rest


def parse(text):
    width, columns, rows = locate_header(text.lstrip("\ufeff"))
    findings = []
    parts, refs = {}, {}
    count = 0

    for number, row in enumerate(rows, 2):
        count += 1

        def report(code, message, severity="error"):
            findings.append(dict(row=number, severity=severity, code=code, message=message))

        if len(row) != width:
            report("FIELD_COUNT_MISMATCH", f"Expected {width} cells, found {len(row)}.")
            continue

        def cell(field):
            return row[columns[field]] if field in columns else ""

        part = cell("mpn").upper()
        if not part:
            report("MISSING_MPN", "Provide a manufacturer part number.")
        if not cell("manufacturer"):
            report("MISSING_MANUFACTURER", "Manufacturer is blank. Check the source line.", "warning")
        if not QUANTITY.fullmatch(cell("quantity")):
            report("INVALID_QUANTITY", "Use a positive whole number of parts.")
        if part:
            first = parts.setdefault(part, number)
            if first != number:
                report("REPEATED_MPN", f"Part also on row {first}. Verify separate placements.", "warning")
        conflicts = []
        for raw in TOKEN.split(cell("references")):
            if not raw:
                continue
            ref = raw.upper()
            if ref in refs:
                conflicts.append(refs[ref])
            else:
                refs[ref] = number
        if conflicts:
            report("DUPLICATE_REFERENCE",
                   f"Repeated placements: {len(conflicts)}. First recorded on row {min(conflicts)}.")
    return dict(row_count=count, issues=findings)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", nargs="?", default="-", help="Input path, or - for stdin")
    args = cli.parse_args()
    try:
        blob = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        report = parse(blob.decode("utf-8-sig"))
    except (OSError, csv.Error, ValueError) as exc:
        cli.exit(2, f"Cannot parse file: {exc}\n")
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
