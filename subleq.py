"""
SUBLEQ - One Instruction Set Computer (OISC)
============================================

Single instruction:  SUBLEQ A, B, C
  1. result = mem[B] - mem[A]
  2. mem[B]  = result
  3. if result <= 0: jump to C
     else:           pc += 3

Special address  -1  is the I/O port:
  Reading  mem[-1]  consumes one integer from the input stream.
  Writing  mem[-1]  emits one character (chr(value)) to the output stream.

Halt: jump to any negative address other than -1.

Reference: Mavaddat & Parhami (2301); arXiv:2301.13196 uses SUBLEQ /
           FLEQ to program looped Transformers as universal computers.
"""

import sys


# ---------------------------------------------------------------------------
# Core emulator
# ---------------------------------------------------------------------------

def subleq(
    memory: list[int],
    input_stream=None,
    output_stream=None,
    trace: bool = False,
) -> list[int]:
    """
    Execute a SUBLEQ program.

    Args:
        memory:        Flat list of integers (program + data combined).
        input_stream:  Iterable of ints for I/O reads (default: sys.stdin bytes).
        output_stream: List to collect output chars (default: sys.stdout).
        trace:         Print each instruction to sys.stderr.

    Returns:
        Final memory state.
    """
    mem = list(memory)
    pc  = 0

    _in_iter = iter(input_stream) if input_stream is not None else None

    def _read(addr: int) -> int:
        if addr == -1:
            return next(_in_iter) if _in_iter is not None else ord(sys.stdin.read(1))
        return mem[addr]

    def _write(addr: int, value: int) -> None:
        if addr == -1:
            ch = chr(value & 0xFF)
            if output_stream is not None:
                output_stream.append(ch)
            else:
                sys.stdout.write(ch)
                sys.stdout.flush()
        else:
            mem[addr] = value

    while 0 <= pc < len(mem):
        a, b, c = mem[pc], mem[pc + 1], mem[pc + 2]
        # B is the destination; reading mem[B] before the subtract.
        # When B == -1 (I/O port), treat its current value as 0
        # (the port has no persistent state between writes).
        va = _read(a)
        vb = _read(b) if b != -1 else 0
        result  = vb - va

        if trace:
            dest = f"jump {c}" if result <= 0 else f"next ({pc + 3})"
            print(
                f"  pc={pc:4d}  SUBLEQ {a:4d},{b:4d},{c:4d}"
                f"  {vb} - {va} = {result}  -> {dest}",
                file=sys.stderr,
            )

        _write(b, result)
        pc = c if result <= 0 else pc + 3

    return mem


# ---------------------------------------------------------------------------
# Example program builders
# ---------------------------------------------------------------------------

def make_hello_world() -> list[int]:
    """
    Print "Hello, World!\\n" using SUBLEQ.

    Memory layout
    -------------
    [0 .. n-1]  +ord(c) for each character in the message
    [n]         Zero cell Z (initially 0, reset after each char)
    [n+1 ..]    Code: 3 instructions (9 cells) per character

    Per-character sequence for char at data index i, zero cell at Z:

        SUBLEQ  i,  Z, cont   Z = 0 - ord(c) = -ord(c)  (<=0 -> branch to cont)
        SUBLEQ  Z, -1, nxt    OUT = 0 - Z = +ord(c)      (output the character)
        SUBLEQ  Z,  Z, nxt    Z = 0                       (reset zero cell)
    """
    msg   = "Hello, World!\n"
    chars = [ord(c) for c in msg]
    n     = len(chars)
    Z     = n        # zero-cell index
    I     = n + 1    # first instruction index
    SPC   = 9        # cells per character (3 instructions * 3 operands)

    instrs: list[int] = []
    for i in range(len(chars)):
        base = I + i * SPC
        cont = base + 3
        nxt  = base + SPC if i < len(chars) - 1 else -999  # halt after last char
        instrs += [i, Z, cont]   # step 1: negate ord into Z
        instrs += [Z, -1, nxt]   # step 2: output
        instrs += [Z, Z, nxt]    # step 3: reset Z

    return chars + [0] + instrs


def make_echo() -> list[int]:
    """
    Read one character from input and echo it to output, then halt.

    Memory layout
    -------------
    [0]  Z = 0   (scratch cell, holds negated input after read)
    [1]  padding
    Instructions:
        @2  SUBLEQ -1,  Z,  5   Z = 0 - input = -input   (always <=0)
        @5  SUBLEQ  Z, -1,  8   OUT = 0 - Z = +input     (output)
        @8  SUBLEQ  Z,  Z, -999 halt
    """
    return [
        0, 0,            # data: Z at index 0
        -1,  0,  5,      # @2: read char into Z (negated)
         0, -1,  8,      # @5: output -Z = original char
         0,  0, -999,    # @8: halt
    ]


def make_cat() -> list[int]:
    """
    Read characters until a zero byte is received, echoing each one.
    Demonstrates a loop in SUBLEQ.

    Memory layout
    -------------
    [0]  Z     = 0   scratch / zero cell
    [1]  TERM  = 0   holds (possibly negated) terminator check value
    Instructions:
        @2  SUBLEQ -1, Z, 5     read char; Z = -input
        @5  SUBLEQ  Z, -1, 8    output +input (no branch if input > 0)
        @8  SUBLEQ  Z,  Z, 2    reset Z=0, loop back to @2 (always branches)
    Zero input (\\x00): Z = 0 after read; output step emits \\x00 (fine);
    loop continues indefinitely unless caller stops the input stream.
    To stop: raise StopIteration in the input stream.
    """
    return [
        0, 0,            # data
        -1, 0,  5,       # @2: read
         0, -1, 8,       # @5: output
         0,  0, 2,       # @8: loop
    ]


# ---------------------------------------------------------------------------
# Program loader
# ---------------------------------------------------------------------------

def load_program(text: str) -> list[int]:
    """Parse whitespace- or comma-separated integers into a memory list."""
    import re
    tokens = re.split(r"[\s,]+", text.strip())
    return [int(t) for t in tokens if t]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="SUBLEQ one-instruction set computer (OISC) emulator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python subleq.py demo hello
  python subleq.py demo echo --input A
  python subleq.py demo cat  --input "Hello!"
  python subleq.py run my_program.subleq --trace
        """,
    )
    sub = parser.add_subparsers(dest="cmd")

    run_p = sub.add_parser("run", help="Run a SUBLEQ program from a file")
    run_p.add_argument("file", help="Space/comma-separated integers")
    run_p.add_argument("--trace", action="store_true", help="Trace each instruction")
    run_p.add_argument("--input", default="", help="Input string (used as ASCII codes)")

    demo_p = sub.add_parser("demo", help="Run a built-in demo")
    demo_p.add_argument("name", choices=["hello", "echo", "cat"])
    demo_p.add_argument("--trace", action="store_true")
    demo_p.add_argument("--input", default="A", help="Input for echo/cat demos")

    args = parser.parse_args()

    if args.cmd == "run":
        with open(args.file) as fh:
            mem = load_program(fh.read())
        inp = [ord(c) for c in args.input] if args.input else None
        subleq(mem, input_stream=inp, trace=args.trace)

    elif args.cmd == "demo":
        builders = {"hello": make_hello_world, "echo": make_echo, "cat": make_cat}
        mem = builders[args.name]()
        inp = [ord(c) for c in args.input]
        out: list[str] = []
        print(f"[{args.name}: {len(mem)} cells]", file=sys.stderr)
        subleq(mem, input_stream=inp, output_stream=out, trace=args.trace)
        print("".join(out), end="")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()