"""Check a local stream of sensor samples against a versioned JSON policy."""
import argparse
import csv
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys

SCHEMA = ["timestamp_utc", "sensor_id", "value", "unit", "quality"]
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


@dataclass(frozen=True)
class Bounds:
    unit: str
    low: Decimal
    high: Decimal
    gap: int


def unique_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("A policy key occurs twice")
        result[name] = value
    return result


def read_policy(text):
    obj = json.loads(text, object_pairs_hook=unique_keys, parse_float=Decimal)
    if not isinstance(obj, dict) or not obj:
        raise ValueError("Expected a nonempty object keyed by sensor ID")
    policy = {}
    for sensor, spec in obj.items():
        if not sensor or sensor != sensor.strip() or not isinstance(spec, dict):
            raise ValueError("Invalid sensor ID or policy structure")
        if set(spec) != {"unit", "min", "max", "max_gap_seconds"}:
            raise ValueError("Expected exactly unit, min, max and max_gap_seconds")
        unit, low, high, gap = (spec[k] for k in ("unit", "min", "max", "max_gap_seconds"))
        if not isinstance(unit, str) or not unit or unit != unit.strip():
            raise ValueError("Units must be nonempty strings with no surrounding spaces")
        if not all(type(v) in (int, Decimal) and Decimal(v).is_finite() for v in (low, high)):
            raise ValueError("Bounds must be finite JSON numbers")
        if low > high or type(gap) is not int or gap < 0:
            raise ValueError("Invalid range or maximum gap")
        policy[sensor] = Bounds(unit, Decimal(low), Decimal(high), gap)
    return policy


def parse_time(value):
    if not TIMESTAMP.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def parse_number(value):
    if not NUMBER.fullmatch(value):
        return None
    try:
        n = Decimal(value)
        return n if n.is_finite() else None
    except InvalidOperation:
        return None


def validate(stream, policy):
    records = csv.reader(stream, strict=True)
    if next(records, []) != SCHEMA:
        raise ValueError("Expected header " + ",".join(SCHEMA))
    latest = {}
    times = {}
    count, issues = 0, []

    def issue(code, message, severity="error"):
        issues.append({"row": count + 1, "severity": severity, "code": code, "message": message})

    for fields in records:
        count += 1
        if len(fields) != len(SCHEMA):
            issue("FIELD_COUNT_MISMATCH", f"Expected 5 fields, received {len(fields)}.")
            continue
        stamp, sensor, value, unit, quality = fields
        bounds = policy.get(sensor)
        current = parse_time(stamp)
        if current is None:
            issue("INVALID_TIMESTAMP", "Expected a real UTC second as YYYY-MM-DDTHH:MM:SSZ.")
        if bounds is None:
            issue("UNKNOWN_SENSOR", "Sensor ID has no configured policy.")
        number = parse_number(value.strip())
        if number is None:
            issue("INVALID_VALUE", "Reading must be a finite decimal number.")
        elif bounds and not bounds.low <= number <= bounds.high:
            issue("OUT_OF_RANGE", f"Expected a value in [{bounds.low}, {bounds.high}].")
        if bounds and unit != bounds.unit:
            issue("UNIT_MISMATCH", f"Expected unit {bounds.unit}.")
        if quality in ("BAD", "UNCERTAIN"):
            issue("BAD_QUALITY", f"Source flagged this reading as {quality}.", "warning")
        elif quality != "GOOD":
            issue("BAD_QUALITY", "Expected GOOD, BAD or UNCERTAIN.")

        if current is None or bounds is None:
            continue
        first = times.setdefault(sensor, {})
        previous = latest.get(sensor)
        if current in first:
            issue("DUPLICATE_TIMESTAMP", f"First occurrence at row {first[current]}.")
        else:
            first[current] = count + 1
        if previous is not None:
            gap = int((current - previous).total_seconds())
            if gap < 0:
                issue("OUT_OF_ORDER", f"Reading is {-gap} s behind the latest event.", "warning")
            elif gap > bounds.gap:
                issue("STALE_GAP", f"Gap of {gap} s exceeds {bounds.gap} s.", "warning")
        if previous is None or current > previous:
            latest[sensor] = current
    return {"row_count": count, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("policy", type=Path)
    parser.add_argument("--fail-on-error", action="store_true", help="Exit 1 on any error finding")
    args = parser.parse_args()
    try:
        policy = read_policy(args.policy.read_text(encoding="utf-8-sig"))
        with args.input.open("r", encoding="utf-8-sig", newline="") as stream:
            report = validate(stream, policy)
    except (OSError, csv.Error, ValueError, InvalidOperation) as exc:
        parser.exit(2, f"Invalid input: {exc}\n")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int(args.fail_on_error and any(i["severity"] == "error" for i in report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
