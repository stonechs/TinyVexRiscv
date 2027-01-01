# Multi-Cycle Multiplication and Bit-Serial Shifts in Fazy ASIC V6.0.22

[Chinese edition](asic_v6.0.22_mul_shift.md) · RTL tag `asic-v6.0.22` · Commit `e07a17c5` · RV32I + Zmmul

Cycle counts start when the instruction enters the execute stage (EX) and assume no external stalls. After its last EX cycle, the instruction spends one cycle in the memory stage (MEM) to commit the result.

**Multiplication and shifts share a single 32-bit datapath.** A shift moves one bit per cycle. A multiply examines one multiplier bit per cycle. Both instructions keep intermediate results in the EX-to-MEM writeback register. Shifting left for the low half of a product and right for the high half lets the CPU compute either half without storing the full 64-bit product.

## 1. Instruction latency

| Instruction | Operation | EX cycles | Cycles including MEM |
|---|---|---:|---:|
| SLL, SLLI | Shift left by N bits, filling with zeros | N+1 | N+2 |
| SRL, SRLI | Shift right by N bits, filling with zeros | N+1 | N+2 |
| SRA, SRAI | Shift right by N bits, replicating the original sign bit | N+1 | N+2 |
| MUL | Low 32 bits of the product | 8, 16, or 32 | 9, 17, or 33 |
| MULH | High 32 bits of signed rs1 × signed rs2 | 33 | 34 |
| MULHSU | High 32 bits of signed rs1 × unsigned rs2 | 33 | 34 |
| MULHU | High 32 bits of unsigned rs1 × unsigned rs2 | 33 | 34 |

Register shifts take N from `rs2[4:0]`. Immediate shifts use instruction bits `[24:20]`. Both encodings cover 0 through 31. This configuration implements all four Zmmul instructions. DIV, DIVU, REM, and REMU are unsupported.

## 2. Shared hardware

The diagram shows the paths used by shifts and multiplies. W is the 32-bit EX-to-MEM writeback register. T supplies the bit that enters the most significant position on a right shift.

```text
 rs1 ──────────────────┐                 rs1[index]
 0 ────────────────────┤                     │
 {W[30:0], 0} ─────────┤                     ▼
 {T, W[31:1]} ─────────┤              Select rs2 or 0
                       ▼                     ▼
                    Input A               Input B
                       └──────────┬──────────┘
                                  ▼
                       32-bit adder/subtractor ───► Update T on multiply
                                  │
                                  ▼
                         Writeback register W
                            │            │
                            ▼            ▼
                 Next-cycle feedback   Write rd on MEM commit
```

| Hardware | Shift | Multiply | Other use |
|---|---|---|---|
| Two synchronous register file read ports | Hold the operand and register shift amount | Hold rs1 and rs2 | Read operands for other instructions |
| 32-bit adder/subtractor | Pass input A through by setting B to zero | Accumulate partial products and apply sign corrections | Add, subtract, compare, and calculate addresses |
| 32-bit writeback register W | Hold the current shifted value | Hold the low 32 bits of the partial product | Hold a result awaiting commit |
| 5-bit counter `count` | Track the remaining shifts | Select the next multiplier bit | Capture an immediate field at issue |
| One bit T | Hold zero or the sign bit of rs1 | Hold bit 32 of the partial product | Store one bit of the internal opcode |
| Grouped zero detection | Unused | Select the scan range on the first MUL cycle | Test equality for BEQ and BNE |

The adder writes its output directly into W. **The shift occurs when the next cycle reads W.** Input A takes each bit from the adjacent position in W, with the direction selected at the adder input. This timing explains both the initial load cycle for a shift and the final right shift for a high-half multiply.

## 3. Why a shift takes N+1 EX cycles

The first cycle passes rs1 through the adder into W and determines the shift amount and fill bit. If N is zero, execution ends in that cycle. Otherwise, each subsequent cycle shifts W by one bit. A cycle that starts with `count=1` performs the final shift.

Consider `slli x3, x1, 3` with `x1=5`. The table shows the counter value at the start of each shift cycle and labels the initial load separately.

| Cycle | Stage | count | Operation | Result at end of cycle |
|---:|---|---:|---|---:|
| 1 | EX | Load | W ← rs1, retain the shift amount of 3 | 5 |
| 2 | EX | 3 | W ← W << 1 | 10 |
| 3 | EX | 2 | W ← W << 1 | 20 |
| 4 | EX | 1 | W ← W << 1, advance to MEM | 40 |
| 5 | MEM | — | x3 ← W | 40 |

SRL and SRA use the same 31 connections between adjacent bit positions. Only T differs. Shifting `0x80000004` right by two bits gives `0x20000001` with SRL and `0xE0000001` with SRA. For SRA, the first cycle captures the sign bit of rs1 in T. Each subsequent shift copies that bit into the top position.

## 4. How MUL computes the low 32 bits

MUL scans rs1 from the most significant bit toward the least significant bit. The first cycle starts with an accumulator value of zero. Each subsequent cycle shifts W left by one bit. A multiplier bit of 1 selects rs2 for addition. The same recurrence describes every step.

```text
W ← (2 × W + rs1[i] × rs2) mod 2³²
```

Since `rs1[i]` is either 0 or 1, a multiplexer selects zero or rs2. Bits shifted out of the top of W can never affect the low 32 bits again. For the same operand bit patterns, signed and unsigned multiplication produce identical low halves.

### Skipping leading zeros

The first cycle always processes bit 31. In parallel, the branch zero-detection logic checks the upper bits of rs1. When bit 31 is zero, adder input B is zero, so the shared OR operation returns rs1. When bit 31 is one, the top bit of the OR result is necessarily one, selecting the full 32-cycle scan.

| Unsigned value of rs1 | count after cycle 1 | Bits scanned in order | EX cycles |
|---|---:|---|---:|
| 0–127 | 7 | Bit 31, then bits 6 down to 0 | 8 |
| 128–32767 | 15 | Bit 31, then bits 14 down to 0 | 16 |
| 32768–0xFFFFFFFF | 31 | Bits 31 down to 0 | 32 |

Only rs1 controls the scan length. With `rs1=5, rs2=100000`, MUL takes 8 EX cycles. Swapping the operands gives the same product in 32 EX cycles. Values of 0 and 1 in rs1 still take 8 cycles. Negative two’s-complement values have bit 31 set and take 32 cycles.

### Computing 5 × 7 in eight cycles

With rs1 equal to 5 and rs2 equal to 7, the first cycle establishes that bits 30 through 7 of rs1 are all zero. The scan can resume at bit 6.

| EX cycle | count | Bit scanned | Bit value | Calculation | W at end of cycle |
|---:|---:|---|---:|---|---:|
| 1 | Initial | Bit 31 | 0 | 0 + 0 | 0 |
| 2 | 7 | Bit 6 | 0 | 0 × 2 + 0 | 0 |
| 3 | 6 | Bit 5 | 0 | 0 × 2 + 0 | 0 |
| 4 | 5 | Bit 4 | 0 | 0 × 2 + 0 | 0 |
| 5 | 4 | Bit 3 | 0 | 0 × 2 + 0 | 0 |
| 6 | 3 | Bit 2 | 1 | 0 × 2 + 7 | 7 |
| 7 | 2 | Bit 1 | 0 | 7 × 2 + 0 | 14 |
| 8 | 1 | Bit 0 | 1 | 14 × 2 + 7 | 35 |

MEM writes 35 to the destination register in cycle 9.

## 5. Why a high-half multiply needs only 32 bits plus one extra bit

MULHU, MULHSU, and MULH scan from bit 0 through bit 31. Each step determines one more bit at the low end of the product. All later terms affect only higher positions, so the next right shift can discard that bit. After 32 right shifts, the entire low half has dropped out, leaving the high half.

For unsigned MULHU, let `P = {T, W}` denote the 33-bit partial product. All right shifts in this example are logical.

```text
EX 1       P ← rs1[0] ? rs2 : 0
EX 2–32    P ← (P >> 1) + (rs1[i] ? rs2 : 0)    i = 1–31
EX 33      W ← P >> 1                            No further addition
MEM        rd ← W
```

### Carry propagation and the final MULHU cycle

Take `rs1=3` and `rs2=0xC0000000`. The full product is `0x00000002_40000000`, so the expected high half is 2.

| EX cycle | Bit scanned | Calculation | Final T | Final W |
|---:|---|---|---:|---|
| 1 | Bit 0 = 1 | Add rs2 | 0 | `0xC0000000` |
| 2 | Bit 1 = 1 | `0x60000000 + 0xC0000000` | 1 | `0x20000000` |
| 3 | Bit 2 = 0 | Shift `0x1_20000000` right once | 0 | `0x90000000` |
| 4–32 | Bits 3–31 are all zero | Shift right 29 more times | 0 | `0x00000004` |
| 33 | None | Shift right once more | — | `0x00000002` |

T preserves the carry from cycle 2 for the right shift in cycle 3. By the end of cycle 32, the CPU has processed all 32 multiplier bits but performed only 31 right shifts. Cycle 33, the **drain cycle**, disables the multiplier input and performs the last right shift. All three high-half instructions take exactly 33 EX cycles.

### Signed multiplication

For signed rs1, bit 31 has a weight of −2³¹. MULH and MULHSU process it in cycle 32. If it is set, the shared integer adder/subtractor subtracts rs2. For MULHU, bit 31 has a positive weight, so the same cycle uses conditional addition.

MULH also interprets rs2 as signed. The RTL derives T from the carry, the add/subtract control, and the signs of both adder inputs. This supplies the correct top bit on the next right shift. For `rs1=0xFFFFFFFF` and `rs2=2`, MULHU returns `0x00000001`, while MULH and MULHSU both return `0xFFFFFFFF`.

## 6. How the pipeline protects uncommitted results

Suppose A is an ordinary instruction, B shifts left by three bits, and C reads B’s result. Assume the instruction fetch unit has the next instruction ready.

| Stage | Cycle 1 | Cycle 2 | Cycle 3 | Cycle 4 | Cycle 5 | Cycle 6 | Cycle 7 | Cycle 8 |
|---|---|---|---|---|---|---|---|---|
| EX | A | — | B loads W | B shift 1 | B shift 2 | B shift 3 | — | C |
| Valid MEM | — | A | — | — | — | — | B | — |

1. A commits on the falling edge of cycle 2. B first uses W in cycle 3. If A is a load awaiting a response, the pipeline stalls until A can commit.
2. Decode stops issuing instructions while B occupies EX. The register file read ports hold their operands, and W can change every cycle. MEM remains invalid during the intermediate steps, so those values never reach the architectural registers.
3. B enters MEM only after its final EX cycle. It writes back on the falling edge of cycle 7. C reads its operands on the next rising edge and sees the new value even when a source register matches B’s destination.
4. The current instruction owns the adder throughout its multi-cycle execution. Once EX is idle, the fetch unit can use the same adder to calculate the PC.

## 7. Changes and verification in V6.0.22

V6.0.22 removes the separate first-cycle decrement for register shifts. Register shifts load N directly. Immediate shifts keep the N captured at issue. Subsequent cycles share the calculation `nextCount = count - 1`.

MUL uses `nextCount` as the bit index. High-half multiplies use its 5-bit complement to scan in the opposite direction. They process bit 31 at `count=1` and drain at `count=0`. V6.0.22 also regroups the multiplexers that select the upper 16 bits of rs1. Both changes preserve instruction latency.

| Scope | LUTs (V6.0.21 → V6.0.22) | FF | ALU | BSRAM | DSP |
|---|---:|---:|---:|---:|---:|
| CPU | 252 → 248 | 66 | 32 | 2 | 0 |
| SoC including CPU | 480 → 475 | 193 | 67 | 8 | 0 |

These are totals for each hierarchy level. FF, ALU, BSRAM, and DSP counts stayed the same. SoC utilization rose from 406 to 411 CLS, and post-route global Fmax rose from 27.300 MHz to 27.676 MHz. Both versions scored 1.028133 CoreMark/MHz with Zmmul and `-O3`, and 0.697242 DMIPS/MHz over 100 Dhrystone iterations in short simulation runs.

V6.0.22 passed 198 shift latency checks and 916 multiplication checks. The tests cover shift amounts 0 through 31 for all six shift instructions, both MUL latency thresholds, all 32 single-bit multiplier patterns, signed boundary values, and overlapping source and destination registers. The cycle tables above follow the RTL. The [release verification report](../docs/asic_reports/asic_v6.0.22.md) describes the full regression, post-route simulation, and benchmark methodology. This version has not been tested on a board.

## 8. Source and test references

| Topic | V6.0.22 source |
|---|---|
| Adder inputs, shift feedback, and extension bit | [FazyDatapath.scala · FazySrc](../src/fazy/scala/FazyDatapath.scala#L191) |
| Branch zero detection and MUL leading zeros | [FazyDatapath.scala · FazyAlu](../src/fazy/scala/FazyDatapath.scala#L255) |
| Multiplier bit selection, counter, continuation, and drain | [FazyDatapath.scala · FazyShift](../src/fazy/scala/FazyDatapath.scala#L315) |
| Issue interlock, fill bit, and writeback register | [FazyPipeline.scala](../src/fazy/scala/FazyPipeline.scala#L22) |
| Read port retention and falling-edge commit | [FazyRegFile.scala](../src/fazy/scala/FazyRegFile.scala#L18) |
| Conditions for using the adder to calculate the PC | [FazyFetch.scala](../src/fazy/scala/FazyFetch.scala#L138) |
| Independent latency and result checks | [serial_mul_tb.v](../tests/asic/serial_mul_tb.v#L33) |
| Regression script | [test_shift.ps1](../script/fpga/test_shift.ps1) |
