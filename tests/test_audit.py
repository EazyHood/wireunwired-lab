import itertools
import json
from pathlib import Path
import unittest
from audit.check import audit, InvalidReport

ROOT = Path(__file__).resolve().parents[1]


def row(refs, qty=1, mpn="ABC"):
    return {"refs": refs, "mpn": mpn, "quantity": qty}


def evaluate(rows, explain=False):
    case = {"case_id": "x", "rows": rows}
    return audit([case], explain=explain)["benchmark_answers"][0]


class AuditTests(unittest.TestCase):
    def test_case_boundaries(self):
        cases = [{"case_id": name, "rows": [row("X1")]} for name in ("a", "b")]
        self.assertEqual([c["issues"] for c in audit({"cases": cases})["benchmark_answers"]], [[], []])

    def test_reference_matching(self):
        self.assertEqual(evaluate([row("J9, J9", 2), row("j9")])["issues"], [])
        result = evaluate([row("D3, D4", 2), row("D5"), row("D4"), row(" D4 ")], True)
        self.assertEqual(result["rows_by_issue"], {"duplicate_reference": [1, 3, 4]})

    def test_independent_labels(self):
        for refs, qty, part in itertools.product(["", " , ", "U1", "U1,,U2,"], [-1, 0, 1, 2, 3], ["", " ", "R"]):
            count = {"": 0, " , ": 0, "U1": 1, "U1,,U2,": 2}[refs]
            conditions = {"invalid_quantity": qty < 1, "quantity_mismatch": count != qty,
                          "missing_mpn": not part.strip(), "missing_reference": count == 0}
            labels = [k for k, v in conditions.items() if v]
            self.assertEqual(evaluate([row(refs, qty, part)])["issues"], sorted(labels))

    def test_case_names_have_no_semantic_weight(self):
        data = json.loads((ROOT / "audit/example.json").read_text("utf-8"))
        a = audit(data)["benchmark_answers"]
        for n, case in enumerate(data["cases"]):
            case["case_id"] = str(81 - n)
            case["rows"].reverse()
        b = audit(data)["benchmark_answers"]
        self.assertEqual([i["issues"] for i in a], [i["issues"] for i in b])

    def test_invalid(self):
        for value in ["1", True, None, 3.5]:
            with self.assertRaises(InvalidReport):
                evaluate([row("C1", value)])
        with self.assertRaises(InvalidReport):
            audit([{"case_id": "same", "rows": []}] * 2)
        with self.assertRaises(InvalidReport):
            evaluate([{}])
