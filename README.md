# Bench notes · WireUnWired

Four independent instruments for checking what crosses an interface. An empty part number, a late sample and a low stop bit each leave a different kind of evidence. Pick the input you have and run the corresponding check from this directory.

| Input | What to run | Evidence |
| --- | --- | --- |
| [Parts list](parts/) | `node parts/test.mjs` | 126 WebAssembly reports, including 5,000 placements |
| [Parts list in Python](parts/) | `python parts/read.py parts/example.csv` | [Row evidence](parts/example-output.json) for human review |
| [Case bundle](audit/) | `python audit/check.py audit/example.json --explain` | [Machine-readable labels](audit/example-output.json) and the rows responsible |
| [Archived samples](sensor/) | `python sensor/check.py sensor/example.csv sensor/policy.json` | [Timing and data diagnostics](sensor/example-output.json) |
| [8N1 serial line](uart/) | `python uart/run.py` | [777 bytes and 13 framing errors](uart/verified.log) plus a [failing control](uart/negative.log) |

Run all three Python suites together with `python -m unittest discover -s tests -v`. The scripts use Python 3.12's standard library. The serial bench requires Icarus Verilog. The parser binary can be tested directly in Node.js. Its [source and build instructions](parts/) are included.

## Reuse and provenance

The programs, tests and fixtures are provided under the [MIT license](LICENSE). OpenAI Codex assisted with implementation, documentation and automated testing for all four entries. The test fixtures are synthetic. Each instrument runs locally without credentials, network requests or access to installed equipment. The challenge organizers evaluate submissions separately from the checks reported here.
