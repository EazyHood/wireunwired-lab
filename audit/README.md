# WU-BOM-004 · Audit by case

A parts list can have several problems in a single line. The checker evaluates each condition independently. For example, zero units with one reference produces both `invalid_quantity` and `quantity_mismatch`.

```sh
python audit/check.py audit/example.json
python audit/check.py audit/example.json --explain
python -m unittest tests.test_audit -v
```

The first command prints the submission object. Supply your own local JSON export to run against a different suite. The second command adds row numbers for human inspection. It shows both sides of any collision. The submitted labels always come from the first command.

The input is an array of cases or an object containing that array under `cases`. Each case has a distinct string ID in `case_id` and an array of `rows`. Every row has a string `mpn`, a string `refs` and an integer `quantity`. Booleans and quoted numerals violate this input contract. A schema error exits with status 2 before writing any answer.

References are comma-separated. Whitespace around a token is stripped, empty tokens are ignored, and case matters. A duplicate means the same token occurs on separate lines of one case. The quantity counts every nonempty token, including repetitions on one line. The checker retains case order and sorts the unique labels in each answer. Storage grows in proportion to the current case's distinct references and the output.

The example is synthetic. A benchmark participant's private cases, account identifiers and keys are unnecessary. Python 3.12 standard library only. [Challenge brief](https://wireunwired.com/arena-bounty/wu-bom-004-automated-output-benchmark/).
