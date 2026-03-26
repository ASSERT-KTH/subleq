# SUBLEQ — One-Instruction Set Computer (OISC)

A minimal, well-documented Python emulator for the **SUBLEQ** architecture,
together with a small library of example programs and a full test suite.

## Background

SUBLEQ (*SUBtract and Branch if Less than or EQual to zero*) is a
**One-Instruction Set Computer (OISC)**: a theoretical model of computation in
which a single instruction type is sufficient for universal computation
(Mavaddat & Parhami, 1988).

The single instruction is:

```
SUBLEQ  A, B, C
```

| Step | Operation |
|------|-----------|
| 1 | `result ← mem[B] − mem[A]` |
| 2 | `mem[B]  ← result` |
| 3 | if `result ≤ 0`: jump to `C`; else `PC ← PC + 3` |

**I/O port.** Address `−1` is a virtual I/O port.
Reading `mem[−1]` consumes one integer from the input stream;
writing to `mem[−1]` emits `chr(value & 0xFF)` to the output stream.

**Halt.** Jumping to any negative address other than `−1` halts the machine
(the program counter leaves the valid range `[0, len(memory))`).

SUBLEQ programs are also studied in the context of looped Transformers as
universal computers; see Giannou et al. (arXiv:2301.13196).

## Repository layout

```
subleq.py        Core emulator + example program builders + CLI
test_subleq.py   pytest test suite
```

## Installation

No dependencies beyond a standard Python 3.10+ installation.

```bash
git clone <repo-url>
cd subleq
```

To run the test suite:

```bash
python -m pytest test_subleq.py -v
```

## Usage

### Command-line interface

```bash
# Built-in demos
python subleq.py demo hello
python subleq.py demo echo --input A
python subleq.py demo cat  --input "Hello!"

# Run a program from a file (space- or comma-separated integers)
python subleq.py run my_program.subleq
python subleq.py run my_program.subleq --trace   # print each instruction
```

### Python API

```python
from subleq import subleq, make_hello_world

# Execute a program; returns the final memory state
mem = make_hello_world()
final = subleq(mem)

# Supply input and capture output
out: list[str] = []
subleq(mem, input_stream=[65, 66], output_stream=out)
print("".join(out))

# Trace execution to stderr
subleq(mem, trace=True)
```

#### `subleq(memory, input_stream=None, output_stream=None, trace=False)`

| Parameter | Type | Description |
|-----------|------|-------------|
| `memory` | `list[int]` | Program + data (not mutated) |
| `input_stream` | iterable of `int` | ASCII codes read by the I/O port |
| `output_stream` | `list[str]` | Characters appended by the I/O port; if `None`, written to `sys.stdout` |
| `trace` | `bool` | Print each instruction to `sys.stderr` |

Returns the final memory state as a new `list[int]`.

### Program loader

```python
from subleq import load_program

mem = load_program("0 0 -999")          # space-separated
mem = load_program("0, 0, -999")        # comma-separated
mem = load_program(open("prog.sq").read())
```

## Example programs

| Builder | Description |
|---------|-------------|
| `make_hello_world()` | Prints `Hello, World!\n` |
| `make_echo()` | Reads one character from input and echoes it |
| `make_cat()` | Reads characters until the input stream is exhausted, echoing each one |

## References

- F. Mavaddat and B. Parhami, "URISC: The Ultimate Reduced Instruction Set
  Computer," *Int. J. Electrical Engineering Education*, 25(4):327–334, 1988.
- A. Giannou, S. Rajput, J.-y. Shen, K. Lee, J. D. Lee, and T. Papailiopoulos,
  "Looped Transformers as Programmable Computers," arXiv:2301.13196, 2023.
