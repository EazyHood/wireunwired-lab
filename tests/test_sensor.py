from io import StringIO
import csv
import json
import subprocess
import sys
from pathlib import Path
import unittest

from sensor.check import read_policy, validate, SCHEMA

BASE = Path(__file__).resolve().parents[1]
POLICY = read_policy((BASE / "sensor/policy.json").read_text())
HEADER = ",".join(SCHEMA) + "\r\n"


def report(*rows):
    return validate(StringIO(HEADER + "\r\n".join(rows) + "\r\n"), POLICY)


def errors(*rows):
    return [(i["row"], i["code"], i["severity"]) for i in report(*rows)["issues"]]


class SensorTests(unittest.TestCase):
    def test_boundaries_and_interleaving(self):
        self.assertEqual(errors('2024-02-29T23:59:00Z,"KILN,1",-40,C,GOOD',
                                '2024-02-29T23:59:10Z,AIR,0,bar,GOOD',
                                '2024-03-01T00:00:30Z,"KILN,1",1.6e2,C,GOOD',
                                '2024-03-01T00:01:10Z,AIR,12.5,bar,GOOD'), [])

    def test_duplicate_and_backfill(self):
        stamps = ["00:00:00", "00:02:01", "00:00:00", "00:04:01"]
        got = errors(*(f"2026-01-01T{t}Z,AIR,7,bar,GOOD" for t in stamps))
        self.assertEqual(got, [(3, "STALE_GAP", "warning"), (4, "DUPLICATE_TIMESTAMP", "error"),
                               (4, "OUT_OF_ORDER", "warning")])

    def test_quality_and_decimals(self):
        self.assertEqual(errors("2026-08-01T01:00:00Z,AIR,12.500000000000000001,psi,UNCERTAIN",
                                "2026-08-01T01:00:01Z,AIR,4,bar,BAD",
                                "2026-08-01T01:00:02Z,AIR,4,bar,OK"),
                         [(2, "OUT_OF_RANGE", "error"), (2, "UNIT_MISMATCH", "error"),
                          (2, "BAD_QUALITY", "warning"), (3, "BAD_QUALITY", "warning"),
                          (4, "BAD_QUALITY", "error")])

    def test_malformed(self):
        for stamp in ("2023-02-29T03:00:00Z", "2024-01-01T00:00:00.0Z",
                      "2026-01-01T24:00:00Z", "2024-01-01T00:00:00+00:00", "2024-1-1T0:0:0Z", ""):
            self.assertEqual(errors(stamp + ",AIR,0,bar,GOOD"), [(2,"INVALID_TIMESTAMP","error")])
        for v in ("NaN", "Inf", "1_000", "12 volts", "", "-Infinity", "."):
            self.assertEqual(errors("2026-01-01T00:00:00Z,AIR,"+v+",bar,GOOD"),
                             [(2, "INVALID_VALUE", "error")])
        self.assertEqual(errors("bad", "2026-01-01T00:00:00Z,X,1,bar,GOOD"),
                         [(2,"FIELD_COUNT_MISMATCH","error"),(3,"UNKNOWN_SENSOR","error")])

    def test_record_numbers(self):
        d = report('2026-01-01T00:00:00Z,"field\nwith ""quotes""",1,C,GOOD', "", 'short')
        self.assertEqual([v["row"] for v in d["issues"]], [2,3,4])
        self.assertEqual(d["row_count"], 3)
        with self.assertRaises(csv.Error):
            report('"unfinished')
        with self.assertRaises(ValueError):
            validate(StringIO("wrong\n"), POLICY)
        self.assertEqual(validate(StringIO(HEADER), POLICY), {"row_count":0, "issues":[]})

    def test_policy_validation(self):
        for case in ['{}', '[]', '{"x":1,"x":2}', '{"A": {"unit":"C","min":2,"max":1,"max_gap_seconds":0}}',
                     '{"A": {"unit":"C","min":0,"max":1,"max_gap_seconds":true}}',
                     '{"A": {"unit":"C","min":0,"max":Infinity,"max_gap_seconds":1}}']:
            with self.assertRaises(ValueError):
                read_policy(case)

    def test_cli(self):
        result = subprocess.run([sys.executable, "sensor/check.py", "sensor/example.csv",
                                 "sensor/policy.json", "--fail-on-error"], cwd=BASE,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), json.loads((BASE/"sensor/example-output.json").read_text()))
        self.assertEqual(result.stderr, "")
