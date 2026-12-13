# WU-OPS-003 · Event-time checks for CSV logs

Compare an archived UTF-8 file with a local JSON policy. The tool has no network or equipment interface. It reports data quality for human review and provides no control or protective function.

```sh
python sensor/check.py sensor/example.csv sensor/policy.json
python -m unittest tests.test_sensor -v
```

Read [the example output](example-output.json). Row 4 shows why the checks must be independent. A 95-second interval and an out-of-range reading can occur together. The delayed sample at row 7 does not roll back the event clock, so row 8 is exactly on the 90-second boundary.

## Contract

The header is `timestamp_utc,sensor_id,value,unit,quality`. CSV quoting, escaped quotes, UTF-8 BOM, LF and CRLF are supported. Row numbers refer to logical records, including a quoted field spanning physical lines. The header counts as row 1. A blank or wrong-width record counts once and gets a single FIELD_COUNT_MISMATCH. Broken CSV quoting, an invalid policy, a wrong header or an unreadable file exits 2 without an incomplete report.

| Policy key | Meaning |
| --- | --- |
| Each top-level key | Exact sensor ID, unique and nonempty |
| unit | Exact, case-sensitive unit label |
| min and max | Inclusive, finite JSON numbers in the declared unit |
| max_gap_seconds | Nonnegative integer, maximum permitted interval between successive record highs |

A timestamp must be a real calendar second in UTC with a literal T and Z, without offsets or fractions. Values accept signed decimal and scientific notation, with optional surrounding whitespace. The checker rejects NaN and infinity. No implicit unit conversion takes place. The range check always uses the numeric field, and unit mismatches are diagnosed separately.

## Event order and evidence

Every valid timestamp on a configured sensor counts as an event even if its reading is bad. Bad timestamps and unknown sensors never update the sensor clock. All previous timestamps for that sensor participate in duplicate detection. An old duplicate therefore gets both DUPLICATE_TIMESTAMP and OUT_OF_ORDER. STALE_GAP only appears for a new high strictly beyond the allowed interval. A late backfill cannot create another gap by moving the clock backward.

Within a record, diagnostics run in the fixed order of timestamp, sensor, value, unit, quality, duplicate and ordering. BAD and UNCERTAIN produce BAD_QUALITY warnings. Unknown quality strings produce BAD_QUALITY errors. Gaps and ordering reversals are warnings. Other findings are errors.

The default exit code is 0 for a complete report. Add `--fail-on-error` to exit 1 when any error is reported. Input is streamed once. Exact duplicate detection stores one timestamp and row index per distinct sensor event. The report holds all findings in memory.

[Challenge brief](https://wireunwired.com/arena-bounty/wu-ops-003-industrial-sensor-validator/). Tested with Python 3.12 standard library only.
