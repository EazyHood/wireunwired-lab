"""Contract and hostile-input tests for the independent Python reader."""
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest

from parts.read import ALIASES, parse

ROOT = Path(__file__).resolve().parents[1]
HEADER = "MPN,Manufacturer,Quantity,Reference Designators\n"


class PartsTests(unittest.TestCase):
    def test_committed_output(self):
        src = (ROOT / "parts/example.csv").read_text(encoding="utf-8")
        expected = json.loads((ROOT / "parts/example-output.json").read_text(encoding="utf-8"))
        self.assertEqual(parse(src), expected)

    def test_aliases(self):
        names = list(ALIASES)
        for field, options in ALIASES.items():
            for option in options:
                header = names.copy()
                header[names.index(field)] = option.upper()
                self.assertFalse(parse(",".join(header) + "\nX,Y,1,D3")["issues"])

    def test_quote_and_line_endings(self):
        for sep in [",", ";", "\t"]:
            for eol in ["\n", "\r\n", "\r"]:
                doc = StringIO(newline="")
                writer = csv.writer(doc, delimiter=sep, lineterminator=eol, quoting=csv.QUOTE_ALL)
                writer.writerows([["Maker", "Part #", "Qty per PCB", "RefDes", "Note"],
                                  ['Lab, "Sur" Ltd', "C8", "002", "R2,R5", "café\nnorth"],
                                  ["Maker;Ltd", "c8", 1, "r2", ""]])
                obj = parse("\ufeff" + doc.getvalue())
                self.assertEqual(obj["row_count"], 2)
                self.assertEqual([(x["row"], x["code"]) for x in obj["issues"]],
                                 [(3, "REPEATED_MPN"), (3, "DUPLICATE_REFERENCE")])

    def test_invalid_quantities(self):
        for s in ["0", "000", "-1", "3.14", "abc", " ", "+2", "1e2", "⅕"]:
            self.assertEqual([x["code"] for x in parse(HEADER + f"A,Co,{s},Q")["issues"]],
                             ["INVALID_QUANTITY"])

    def test_cross_row_state(self):
        report = parse(HEADER + "A,H,1,A3\nB,,1,A4\nC,X,1,A3 A4 A4\n, S, 4,U2")
        x = report["issues"]
        self.assertEqual([i["code"] for i in x],
                         ["MISSING_MANUFACTURER", "DUPLICATE_REFERENCE", "MISSING_MPN"])
        self.assertIn("placements: 3.", x[1]["message"])
        self.assertIn("row 2.", x[1]["message"])
        self.assertEqual(x[0]["severity"], "warning")

    def test_malformed_width_does_not_poison_index(self):
        result = parse(HEADER + "X,T,1,M5,extra\nX,T,1,M5\nX,T")
        self.assertEqual([(x["row"], x["code"]) for x in result["issues"]],
                         [(2, "FIELD_COUNT_MISMATCH"), (4, "FIELD_COUNT_MISMATCH")])

    def test_rejects_broken_quotes(self):
        with self.assertRaises(csv.Error):
            parse(HEADER + 'A,"unterminated')

    def test_never_echo_field_contents(self):
        report = parse(HEADER + "=PRIVATE,V,1,H5\n=PRIVATE,V,0,H5")
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_streams_and_failures(self):
        for content, code in [(b"\xff", 2), (b"random,garbage\n", 2), (b"", 0)]:
            proc = subprocess.run([sys.executable, "parts/read.py"], input=content,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
            self.assertEqual(proc.returncode, code)
            if code:
                self.assertEqual(proc.stdout, b"")
            else:
                self.assertEqual(json.loads(proc.stdout), dict(row_count=0, issues=[]))

    def test_repeatability(self):
        source = HEADER + "".join(f"U{i},M,1,J{i}\n" for i in range(5000)) + "U9,V,1,J2"
        first = parse(source)
        self.assertEqual(first, parse(source))
        self.assertEqual(first["row_count"], 5001)
        self.assertEqual(len(first["issues"]), 2)
