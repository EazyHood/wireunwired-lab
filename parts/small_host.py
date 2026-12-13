"""Optional compatibility test with Wasmtime 51.0.0 and a two-page memory ceiling."""
from pathlib import Path
import json
import wasmtime

root = Path(__file__).resolve().parents[1]
config = wasmtime.Config()
config.consume_fuel = True
engine = wasmtime.Engine(config)
module = wasmtime.Module.from_file(engine, str(root / "submission.wasm"))
assert not module.imports
store = wasmtime.Store(engine)
store.set_limits(memory_size=131072)
store.set_fuel(10_000_000)
exports = wasmtime.Instance(store, module, []).exports(store)
memory = exports["memory"]
solve = exports["solve"]
assert memory.size(store) == 2
cases = [
    ((root / "parts/example.csv").read_bytes(), 3, 5),
    (b"MPN;Manufacturer;Quantity;Refs\r\nA;B;1;R8\r\nA;B;0;R8", 2, 3),
    (b'MPN\tMFR\tQty\tRef\nA\t"South ""Lab"""\t1\tR5\n', 1, 0),
    (b"MPN,Manufacturer,Quantity,Ref\n" + b"".join(
        f"P{i},K,1,J{i}\n".encode() for i in range(32)), 32, 0),
]
for data, rows, issues in cases:
    encoded = []
    for base, dest in ((0, 65536), (4096, 32768), (256, 256), (8192, 0)):
        store.set_fuel(5_000_000)
        memory.write(store, data, base)
        length = solve(store, base, len(data), dest, 65536)
        assert 0 < length <= 65536
        out = memory.read(store, dest, dest + length)
        doc = json.loads(out)
        assert (doc["row_count"], len(doc["issues"])) == (rows, issues)
        assert memory.size(store) == 2
        encoded.append(bytes(out))
    assert len(set(encoded)) == 1
print("ok: four fixtures at four buffer layouts, byte-identical output, two pages")
