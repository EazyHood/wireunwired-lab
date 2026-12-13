# WU-RTL-002 · When the stop bit stays low

Run the entire self-checking bench from the repository root with Icarus Verilog 13.0 and Python 3.12 available on PATH.

```sh
python uart/run.py
```

The runner uses a temporary directory, prints both tool versions and returns the simulator's exit status. The equivalent simulator command from the repository root is `iverilog -g2012 -Wall -s tb -o rx.vvp uart/uart_rx.sv uart/tb.sv && vvp rx.vvp`.

| Run | Result | Exit |
| --- | --- | --- |
| [Protocol suite](verified.log) | 777 valid bytes, 13 framing errors, 4 rejected glitches | 0 |
| [Negative control](negative.log) | Expected FF but observed 00 on the first transfer | 1 |

Use `python uart/run.py --negative` to reproduce the deliberate mismatch. Only the scoreboard's first expectation changes. Every failed check uses `$fatal(1, ...)`. A 95 ms simulated-time watchdog also rejects a stalled test.

## Sampling budget

The 50 MHz clock period is 20 ns. Rounding 50,000,000 / 115,200 gives 434 cycles per bit, or 8,680 ns against the nominal 8,680.556 ns. The first low after two synchronizer stages starts a 217-cycle wait. If the line is high at that point, the candidate start bit is rejected. Otherwise the receiver samples the eight data bits LSB first and the stop bit at whole-bit intervals from that center.

```text
rx       idle | start | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7 | stop | idle
center          0.5    1.5  2.5  3.5  4.5  5.5  6.5  7.5  8.5  9.5   bit times
action          check  ---------------- capture ---------------  commit or flag
```

A 2.5% transmitter rate deviation shifts the final sample by roughly 0.24 transmitter bits. The driver generates physical bit periods independently of the divider. The scoreboard requires a response between 9.20 and 9.80 transmitted bit periods after each falling start edge. The experiment covers 97.5%, 100% and 102.5% rates with all 256 byte values at each rate. It makes no guarantee beyond that sweep. This is single-point sampling and digital simulation cannot model analog noise or metastability.

## What survives a fault

A good stop bit commits the byte and raises data_valid for exactly one clock. The output then holds that byte until the next good frame or reset. There is no ready signal, FIFO or flow control. A consumer that misses a strobe risks losing the older byte. A bad stop raises framing_error for one clock, leaves the last good byte intact and waits for the line to return high. An extended low gives one error. A fresh start requires a sampled high first.

The monitor checks unknown values, simultaneous strobes, repeated pulses, unexpected events, missing events, byte mismatches, timing and changes without a valid strobe. Four explicit start offsets are 1, 7, 12 and 19 ns after a rising edge. The bench sends adjacent frames, holds a fault low for 13 additional bit periods, injects low pulses from 0.1 to 0.4 bits, then asserts asynchronous reset partway through a byte and restarts on an idle line. Reset release assumes the input has returned high.

[Challenge brief](https://wireunwired.com/arena-bounty/wu-rtl-002-uart-rx-verification/) · [DUT](uart_rx.sv) · [Testbench](tb.sv) · [MIT](../LICENSE)
