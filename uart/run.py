"""Build the self-checking UART bench and propagate the simulator exit code."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--negative", action="store_true", help="Corrupt the first expected byte")
    args = options.parse_args()
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as build:
        out = Path(build) / "rx.vvp"
        try:
            for tool in ("iverilog", "vvp"):
                banner = subprocess.run([tool, "-V"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, check=True).stdout
                print(banner.splitlines()[0], flush=True)
            subprocess.run(["iverilog", "-g2012", "-Wall", "-s", "tb", "-o", out,
                            "uart_rx.sv", "tb.sv"], cwd=root, check=True)
            return subprocess.run(["vvp", out] + (["+negative"] if args.negative else []), cwd=root).returncode
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            print(f"Cannot run simulation: {exc}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main())
