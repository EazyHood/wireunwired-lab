"""Rebuild the no-import WebAssembly module from the source in this directory."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
subprocess.run(["rustc","--edition=2021","--crate-type=cdylib","--target=wasm32-unknown-unknown",
                "-C","opt-level=z","-C","lto=fat","-C","panic=abort","-C","strip=symbols",
                "-C","link-arg=-zstack-size=4194304","--remap-path-prefix",str(root)+"=.",
                "parts/parts.rs","-o","submission.wasm"], cwd=root, check=True)
size = (root / "submission.wasm").stat().st_size
if size > 256 * 1024:
    raise SystemExit("Module exceeds 256 KiB")
print(f"submission.wasm  {size} bytes")
