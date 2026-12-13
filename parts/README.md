# WU-BOM-001 · A reproducible parts-list reader

[submission.wasm](../submission.wasm) is the complete parser. It has no imports. Run `node parts/test.mjs` at the repository root to verify the committed binary. The test suite was run on Node.js 24.16.0. To rebuild using Rust 1.96.0, install the target and run the build script.

```sh
rustup target add wasm32-unknown-unknown
python parts/build.py
node parts/test.mjs
```

For a native stdin-to-stdout CLI, use `rustc --edition=2021 -O parts/parts.rs -o parts-cli`, then `./parts-cli < parts/example.csv` on a Unix shell. The native and Wasm entry points share the same report generator.

## Offline Python review

Run `python parts/read.py parts/example.csv` from the repository root with Python 3.12. The output matches [the sample report](example-output.json). To read stdin, use `python parts/read.py -`. Run `python -m unittest tests.test_parts -v` for ten tests, including 5,001 records, the full [alias list](aliases.json), reordered headers, escaped quotes and a subprocess check of invalid UTF-8. Only the Python standard library is used.

This second implementation uses Python's strict CSV reader. It probes the three possible separators, scores their first nonempty record by distinct recognized fields and keeps the most specific header. The remaining records are consumed in input order. A successful report exits 0, including reports that contain findings. Unreadable input, invalid UTF-8, an unrecognized header and broken CSV quoting exit 2 without partial JSON. Blank physical lines are skipped. For non-ASCII identifiers, Python uses Unicode uppercase while the Wasm parser folds ASCII only. Both readers retain the input text, distinct part numbers, distinct placements and findings in memory. Neither evaluates formulas or expands reference ranges.

## Reading a report

In the [three-line example](example.csv), row 3 repeats the part in row 2 and places one reference twice across the two lines. Separate placements of the same part are possible. The parser emits a warning for the part and an error for the conflicting placement. Row 4 needs a part number, manufacturer and valid quantity. See [the output](example-output.json).

The JSON object has a data-record count in `row_count` and a stable list of `issues`. Rows count logical records starting with the header at 1. Empty lines outside quoted data are skipped. A malformed width emits one FIELD_COUNT_MISMATCH error and skips comparisons for that row to avoid shifting columns. MISSING_MPN and INVALID_QUANTITY are errors. MISSING_MANUFACTURER and REPEATED_MPN are warnings. DUPLICATE_REFERENCE is an error on the later occurrence. Repetitions on the same row count too. Diagnostics give counts and row numbers without echoing proprietary cell values.

## Input conventions

The parser strips an optional UTF-8 signature, reads comma, tab or semicolon separators and selects the header with the most recognized columns, breaking ties by field count. It understands LF, CRLF, CR, embedded newlines, doubled quotes and quoted separators. The first match for each column wins. Header matching ignores ASCII case and punctuation.

| Column | Examples accepted |
| --- | --- |
| MPN | Manufacturer Part Number, Mfr Part No., Part #, P/N, Mfg PN |
| Manufacturer | Mfr, Mfg, Maker, Manufacturer Name, Brand |
| Quantity | Qty, Count, Qty per PCB, Quantity per Board, Total Qty |
| Reference Designators | RefDes, Ref, Refs, Designator, References, RefDes List |

The full alias table is at the start of [parts.rs](parts.rs). Missing columns behave like blank cells. A quantity must consist of decimal digits and include at least one nonzero digit. References split on whitespace, commas, semicolons and vertical bars. Part and reference comparisons ignore surrounding whitespace and ASCII case. Ranges are opaque tokens. The reader assumes balanced quotes and does not infer missing references or compare placement counts with quantity in this track.

## Memory contract

The module exports linear memory and `solve(input, length, output, capacity) -> i32`. Offsets and lengths are bytes. The module starts with exactly two pages. The low 80 KiB are available for host I/O. In the usual layout the host places its input at byte 0 and receives up to 16 KiB at offset 65,536. The remaining 48 KiB hold the stack, constants and scratch storage. Input is copied before output, so offsets may overlap. A successful call returns the UTF-8 JSON length without a terminator. Invalid UTF-8, insufficient output space and unsupported byte ranges return zero. The host should check this before reading the output and refresh memory views after each call. Small reports use a 26 KiB session allocator that resets on each call. Larger working sets require a host that permits memory growth. To supply larger buffers, grow the memory of a fresh instance before calling the solver, and place the buffers above offset 131,072. Keep the original host allocation size for subsequent calls. Any further pages acquired by the module are internal. Use the native CLI for unbounded reports or sheets that exhaust a host's memory allowance.

An optional independent runtime check uses the Python package `wasmtime==51.0.0`. Run `python parts/small_host.py` to verify four inputs at four buffer layouts with a strict 128 KiB memory ceiling. The check compares the returned bytes and validates each report.

[Challenge brief](https://wireunwired.com/arena-bounty/wu-bom-001-resilient-bom-parser/) · [MIT](../LICENSE)
