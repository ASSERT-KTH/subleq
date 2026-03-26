"""
Tests for subleq.py
"""

import pytest
from subleq import subleq, make_hello_world, make_echo, make_cat, load_program


# ---------------------------------------------------------------------------
# Core emulator
# ---------------------------------------------------------------------------

class TestSubleqCore:
    def test_halt_negative_address(self):
        # SUBLEQ 0, 0, -999: result=0, branch to -999 -> halt
        subleq([0, 0, -999])

    def test_single_subtract_no_branch(self):
        # mem[1] = mem[1] - mem[0] = 5 - 3 = 2  (result > 0, no branch -> pc+3 -> halt)
        mem = [3, 5, 99, 0]
        final = subleq(mem)
        assert final[1] == 2

    def test_single_subtract_branch(self):
        # mem[1] = mem[1] - mem[0] = 3 - 5 = -2  (result <= 0, branch to 99 -> halt)
        mem = [5, 3, 99, 0]
        final = subleq(mem)
        assert final[1] == -2

    def test_branch_on_zero(self):
        # result == 0 should also branch
        mem = [3, 3, 99, 0]
        final = subleq(mem)
        assert final[1] == 0

    def test_pc_advances_three_on_no_branch(self):
        # Two instructions; first does not branch, second halts
        # @0: SUBLEQ 6, 7, 99  -> mem[7]-mem[6]=10-3=7 (>0, no branch) -> pc=3
        # @3: SUBLEQ 6, 7, 99  -> mem[7]-mem[6]=7-3=4  (>0, no branch) -> pc=6
        # @6: halt (past end of 9-cell memory? no, len=9 so pc=6 valid)
        # Let's just ensure pc moves forward
        mem = [6, 7, 3,   # @0: subtract mem[6] from mem[7], no branch
               6, 7, -99, # @3: subtract again, halt via negative branch target
               3, 10, 0]
        final = subleq(mem)
        assert final[7] == 10 - 3 - 3  # two subtracts of 3

    def test_memory_not_mutated(self):
        original = [3, 5, 99, 0]
        subleq(original)
        assert original == [3, 5, 99, 0]

    def test_output_stream(self):
        # SUBLEQ Z, -1, nxt: emit chr(Z) where Z holds the negated char value
        # Manually build: write 'A' (65)
        # mem[0]=65 (char), mem[1]=0 (Z)
        # @2: SUBLEQ 0, 1, 5   -> Z = 0 - 65 = -65 (<=0, branch to 5)
        # @5: SUBLEQ 1,-1, 8   -> OUT = 0 - (-65) = 65 = 'A' (<=0? -65<=0 yes, branch 8)
        # @8: SUBLEQ 1, 1,-999 -> halt
        mem = [65, 0,
               0, 1, 5,
               1, -1, 8,
               1, 1, -999]
        out = []
        subleq(mem, output_stream=out)
        assert "".join(out) == "A"

    def test_input_stream(self):
        # Read one int from input into Z (negated), then halt
        # @0: SUBLEQ -1, 0, 3  -> Z = 0 - input (always <=0, branch 3)
        # @3: halt
        mem = [0, -1, 0, 3, 99]
        final = subleq(mem, input_stream=[42])
        assert final[0] == -42

    def test_trace_writes_to_stderr(self, capsys):
        mem = [0, 0, -999]
        subleq(mem, trace=True)
        captured = capsys.readouterr()
        assert "SUBLEQ" in captured.err
        assert "pc=" in captured.err

    def test_io_port_write_masked_to_byte(self):
        # Value 65 + 256 = 321; output should be chr(321 & 0xFF) = chr(65) = 'A'
        # Build: Z=0, data=321
        # @2: SUBLEQ 0, 1, 5   -> Z = 0 - 321 = -321
        # @5: SUBLEQ 1,-1, 8   -> OUT = 0 - (-321) = 321, masked -> 'A'
        # @8: halt
        mem = [321, 0,
               0, 1, 5,
               1, -1, 8,
               1, 1, -999]
        out = []
        subleq(mem, output_stream=out)
        assert "".join(out) == "A"

    def test_halt_when_pc_out_of_range(self):
        # A jump to a pc >= len(mem) should also halt
        mem = [0, 0, 100]  # branch to 100 which is out of range
        subleq(mem)  # should not loop forever

    def test_loop(self):
        # Decrement mem[2] from 3 to 0, counting iterations
        # mem: [1, N, counter, ...]
        # @0: SUBLEQ 0, 2, 3  -> counter -= 1; branch when counter <= 0
        # @3: halt
        # With counter=3 and cell[0]=1, runs 3 times then halts
        mem = [1, 0, 3, 3,   # data: step=1, unused, counter=3, branch_target(unused)
               0, 2, 15,     # @4: SUBLEQ 0,2,15: counter -= step; if <=0 jump 15(halt)
               4, 4, 4]      # @7: noop-ish; won't reach
        # Simpler direct test:
        # @0: SUBLEQ 3, 2, 6  -> mem[2] -= mem[3]=1; branch @6 when <=0
        # @3: SUBLEQ 4, 4, 0  -> noop (always branches to 0, loops)
        # @6: halt (-999)
        mem = [0, 0, 3, 1,   # data: Z=0, unused, counter=3, step=1
               3, 2, 12,     # @4: mem[2] -= mem[3]; branch 12 when <=0
               4, 4, 4,      # @7: noop loop (never reached here)
               -999]         # @12? no, halt via negative jump
        # Simpler: just count to 0
        # mem[0]=counter=3, mem[1]=step=1
        # @2: SUBLEQ 1, 0, 8  -> mem[0] -= 1; if <=0 branch to 8
        # @5: SUBLEQ 5, 5, 2  -> noop, always branch to 2
        # @8: halt
        mem = [3, 1,            # data[0]=counter, data[1]=step
               1, 0, 8,         # @2: counter -= 1; branch @8 when <=0
               5, 5, 2,         # @5: noop (0-0=0 <=0), loop to @2
               0, 0, -999]      # @8: halt
        final = subleq(mem)
        assert final[0] == 0


# ---------------------------------------------------------------------------
# load_program
# ---------------------------------------------------------------------------

class TestLoadProgram:
    def test_space_separated(self):
        assert load_program("1 2 3") == [1, 2, 3]

    def test_comma_separated(self):
        assert load_program("1,2,3") == [1, 2, 3]

    def test_mixed_separators(self):
        assert load_program("1, 2,3  4") == [1, 2, 3, 4]

    def test_negative_numbers(self):
        assert load_program("-1 -999 0") == [-1, -999, 0]

    def test_strips_whitespace(self):
        assert load_program("  5  10  \n") == [5, 10]

    def test_empty_string(self):
        assert load_program("") == []


# ---------------------------------------------------------------------------
# Demo programs
# ---------------------------------------------------------------------------

class TestMakeHelloWorld:
    def test_output(self):
        mem = make_hello_world()
        out = []
        subleq(mem, output_stream=out)
        assert "".join(out) == "Hello, World!\n"

    def test_returns_list_of_ints(self):
        mem = make_hello_world()
        assert isinstance(mem, list)
        assert all(isinstance(x, int) for x in mem)


class TestMakeEcho:
    def test_echo_single_char(self):
        mem = make_echo()
        out = []
        subleq(mem, input_stream=[ord("X")], output_stream=out)
        assert "".join(out) == "X"

    def test_echo_various_chars(self):
        for ch in "aZ0!\n":
            mem = make_echo()
            out = []
            subleq(mem, input_stream=[ord(ch)], output_stream=out)
            assert "".join(out) == ch

    def test_returns_list_of_ints(self):
        mem = make_echo()
        assert isinstance(mem, list)
        assert all(isinstance(x, int) for x in mem)


class TestMakeCat:
    def test_echo_string(self):
        msg = "Hello!"
        mem = make_cat()
        out = []
        subleq(mem, input_stream=[ord(c) for c in msg], output_stream=out)
        assert "".join(out) == msg

    def test_single_char(self):
        mem = make_cat()
        out = []
        subleq(mem, input_stream=[ord("Q")], output_stream=out)
        assert "".join(out) == "Q"

    def test_empty_input_stream(self):
        mem = make_cat()
        out = []
        subleq(mem, input_stream=[], output_stream=out)
        assert out == []

    def test_returns_list_of_ints(self):
        mem = make_cat()
        assert isinstance(mem, list)
        assert all(isinstance(x, int) for x in mem)
