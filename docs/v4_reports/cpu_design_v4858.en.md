# Area Processor and SoC Design Guide

[中文](cpu_design_v4858.md) · **English** · [English PDF](../../output/pdf/cpu_design_v4858.en.pdf)

## 01  The three-stage pipeline

**Tang Nano 4K · VexRiscv Area · V4.8.58**

Area is a 32-bit, single-issue processor that issues and retires instructions in program order. The fetch unit drives synchronous instruction RAM directly. The pipeline has three stages, ID, EX and MEM. MEM includes writeback. Once full, the pipeline can retire one instruction per cycle in the absence of stalls or fetch disruptions.

```text
    +--------------- EX redirect ---------------+
    v                                           |
 Next PC --> I-RAM --> ID --------------------> EX ------> MEM/WB
    ^                  |  |                     ^ |          | |
    +--- prediction ---+  +--> RF read ---------+ |          | |
                                                | +-> D-Bus -+ |
                                                |   RAM/APB    |
                                                +-- bypass ----+
                         RF write <---- falling edge ----------+
```

Instructions move from left to right. Feedback paths return data or redirect fetch. EX issues data requests and MEM consumes read responses. The register file (RF) has a read port for each source operand, RS1 and RS2.

### What each stage does

| Stage | Main work | Output |
|---|---|---|
| ID · Decode | Read instruction fields, select register addresses and predict the next PC | Valid bit, PC, upper 30 instruction bits and return prediction state |
| EX · Execute | Select forwarded operands, compute results, resolve branches and issue loads or stores | Registered DSP result, destination register and compact memory or writeback controls |
| MEM · Writeback | Format loads, forward the final value and write the RF | The instruction retires, freeing MEM for its successor |

### Three choices that affect area and throughput

- **Separate instruction and data RAM.** Fetch and data access can proceed in the same cycle without competing for a port.
- **One shared result register.** The DSP output register holds ordinary ALU results, products and shifts. Both forwarding paths use the final MEM value.
- **Opposite clock edges for RF writes and reads.** MEM writes on the falling edge. The RF reads on the next rising edge. This eliminates a separate WB stage and writeback buffer, at the cost of a half-cycle write timing budget.

> The default build implements an RV32I integer datapath, machine-mode CSRs and four multiply instructions. It does not support compressed instructions or hardware division and remainder. Avoid compiler settings that emit DIV or REM instructions.

Source files · [GenerateArea.scala](../../src/area/scala/GenerateArea.scala) · [AreaSoC.scala](../../src/area/scala/AreaSoC.scala)

## 02  Fetch, decode and branch prediction

Fetch starts at `0x00000000` after reset. The PC is a 13-bit byte address with bits 1 and 0 fixed at zero. `PC[12:2]` selects one of 2,048 instruction words. The generator accepts `PcWidth` values from 6 to 32. Changing that setting alone leaves the physical instruction RAM at 8 KiB.

### From a fetch request to EX operands

1. **Fetch** presents an address to instruction RAM on the rising edge that accepts the request. ID receives the instruction in the next cycle. When ID stalls, fetch stops issuing requests and RAM holds its output.
2. **ID** takes the RF read addresses from instruction bits `[19:15]` and `[24:20]`. If ID can advance, it can issue a predicted target to the fetch port in the same cycle.
3. **On entry to EX**, the RF reads both operands synchronously. EX stores instruction bits `[31:2]`, restores the low bits as `11` and regenerates most control signals. During a stall, the RF uses the held EX instruction for its read addresses.

### Prediction in ID and resolution in EX

| Instruction | Next PC in ID | Check in EX |
|---|---|---|
| Ordinary | PC + 4 | Continue in sequence |
| JAL | Predict taken for a word-aligned target | Confirm the jump and compute PC + 4 for the link |
| Conditional branch | Predict taken for a word-aligned backward target | Compare forwarded operands. Redirect to the target or PC + 4 on a miss |
| JALR | Use the RAS for eligible returns, otherwise fetch in sequence | Compute the target from the latest RS1 and the immediate. Redirect if needed |

**One-entry return address stack (RAS).** When a JAL or JALR writing x1 or x5 advances out of EX, it saves PC + 4. A valid entry predicts `jalr x0, 0(x1)` or the equivalent using x5, unless EX already holds a call or return. A completed return invalidates the entry. Nested calls overwrite it, so EX checks the actual return target.

### Does a correctly predicted jump cost a cycle?

| Prediction | Cycle T | T+1 | T+2 |
|---|---|---|---|
| Taken, correct | ID requests the target | EX confirms it and ID receives the target | Target enters EX |
| Taken, incorrect | ID requests the target | EX redirects and discards the wrong instruction in ID | ID receives the fall-through instruction. EX has a bubble |

This example assumes fetch can accept a request and no other stalls occur. Counting flushes alone cannot measure lost retirement cycles. Redirect priority is CSR, EX correction, ID prediction, then sequential fetch. The paths compute the low three bits separately and share a 10-bit upper adder. JALR preserves the low-bit carry before alignment.

Source files · [AreaFetch.scala](../../src/area/scala/AreaFetch.scala) · [AreaPipeline.scala](../../src/area/scala/AreaPipeline.scala)

## 03  Execution and writeback

### One integer adder and subtractor in EX

Forwarding supplies the latest RS1 and RS2. Operand selection then chooses register values, the PC, immediates or constants. One add/subtract datapath handles integer arithmetic, magnitude comparisons, effective addresses and link addresses. BEQ and BNE test the XOR result for zero. Signed and unsigned comparisons reuse subtraction logic.

The fetch unit computes branch targets in parallel. For example, JALR writes PC + 4 to rd while the target adder computes RS1 plus the immediate for fetch.

### Multiplication, shifts and the EX-to-MEM register

| Operation | Computation in EX | Word selected in MEM |
|---|---|---|
| ADD, logic, CSR reads | Multiply the selected 32-bit result by 1 | Low 32 bits, unchanged |
| MUL, MULH, MULHSU, MULHU | Sign-extend or zero-extend each operand as required, then multiply | Low word for MUL, bits 63 through 32 for the other three |
| SLL, SLLI | Multiply by 2 raised to s | Low 32 bits |
| SRL, SRA and immediate forms | For nonzero s, multiply by 2 raised to (32 − s). Sign-extend for arithmetic shifts | High word for nonzero s, low word for zero |
| SLT, SLTU and immediate forms | Put the comparison bit in bit 32 of operand A and multiply by 1 | High word yields 0 or 1 |

The low five bits of the shift amount give s. One `MULT36X36` uses two DSP blocks. The unit computes the product in EX and captures it in its output register as the instruction enters MEM. A stalled MEM holds the product and word selector together so they stay aligned.

### MEM produces the final writeback value

- **Non-loads** use the registered result. A store takes effect when its EX request is accepted. It retires in MEM without issuing a second write.
- **Loads** use the two low address bits and access format to select a byte or halfword and apply sign or zero extension. The final value drives both the RF write port and the two forwarding paths.
- **Pipeline control** uses a load flag to interpret a shared three-bit field. Loads carry `funct3`. Other instructions carry the rd write enable, machine-mode subtype and xRET flag. The low two address bits also use the DSP output.

> For a halfword load, the address determines writeback bits 15 through 8. An upper-halfword load takes them from bits 31 through 24 of the raw word. A lower-halfword load takes them from bits 15 through 8. Byte loads fill these bits by sign or zero extension.

Source files · [AreaDatapath.scala](../../src/area/scala/AreaDatapath.scala) · [ExMulShift.scala](../../src/area/scala/ExMulShift.scala)

## 04  Data forwarding and stalls

**RS1 and RS2 have independent selectors fed by one MEM writeback value.** With consecutive instructions, n is in EX while n−1 is in MEM. EX compares each five-bit source address with the MEM destination. For forwarding, ID only needs to supply the RF read addresses. It does not need two extra 32-bit operand registers.

### Rules for each source

| Condition | EX action |
|---|---|
| No valid MEM write, rd is x0, or addresses differ | Use the synchronous RF output. The RF initializes x0 to zero and blocks writes to it |
| Address matches and MEM data is ready | Forward the final value. Both sources can select it simultaneously |
| Match, data pending, source in use | Stall EX until the value arrives. Using the old RF value would be incorrect |
| Match, source unused | No data hazard stall for this source. Downstream backpressure can still stall EX |

Two copies of synchronous RAM provide independent RF read ports and share a write port. When MEM completes a write to a nonzero rd, both copies update on the **falling edge of that cycle**. The next rising-edge read already sees the result of n−2. If n−1 also writes the same rd, MEM forwarding takes priority.

### Example 1 · Two consecutive writes to x5

`A  add x5,x1,x2`　→　`B  mul x5,x3,x4`　→　`C  add x6,x5,x5`

| Cycle | ID | EX | MEM | Data flow |
|---|---|---|---|---|
| T | B | A | — | A computes the sum |
| T+1 | C | B | A | A writes x5 on the falling edge. B computes the product |
| T+2 | — | C | B | Both RF ports read A, but both selectors forward B |
| T+3 | — | — | C | If A produced 3 and B produced 20, C writes 40 to x6 |

Changing C to `add x6,x5,x7` forwards B only to RS1. RS2 reads x7. Changing only B’s destination to x8 lets the original C read A directly from the RF. A dash marks an omitted instruction or empty slot.

### Example 2 · Load, add and store

With `x10 = 0x2000`, execute `lw x5,0(x10)`, `add x6,x5,x7` and `sw x6,4(x10)`.

| Cycle | ID | EX | MEM | Data flow |
|---|---|---|---|---|
| T | ADD | LW | — | RAM accepts the read at 0x2000 |
| T+1 | SW | ADD | LW | MEM forwards the load response to ADD’s RS1 |
| T+2 | — | SW | ADD | ADD forwards to SW’s RS2. SW writes to 0x2004 |
| T+3 | — | — | SW | The store retires without a second write |

An on-time RAM response avoids a mandatory load-use bubble. If a response is pending, MEM holds and the dependent EX instruction waits. EX rereads its registers while stalled, so it can still see the updated value after the producer retires.

Source files · [AreaRegFile.scala](../../src/area/scala/AreaRegFile.scala) · [AreaDatapath.scala](../../src/area/scala/AreaDatapath.scala)

## 05  Instruction bus, data bus and APB

### Two independent CPU interfaces

| Interface | Request | Completion |
|---|---|---|
| IBus | Fetch presents a word-aligned PC | Instruction RAM accepts it. ID uses the instruction in the next cycle |
| DBus read | EX supplies the address and access size | A read response arrives one cycle after acceptance. MEM uses the data |
| DBus write | EX supplies address, data and size. The adapter generates byte enables | The command handshake completes the write. There is no separate write response |

The DBus adapter drives a `PipelinedMemoryBus` with 32-bit addresses, 32-bit data and a four-bit byte mask. A command is accepted only when `cmd.valid && cmd.ready` is true. Otherwise EX holds the request and stalls ID and fetch. The SoC stores the previous cycle’s read acceptance in `readPending` to generate `rsp.valid`.

### Why peripheral access takes an extra setup cycle

Consider a timer read issued by `lw` in EX. The direct APB bridge holds the upstream command until the access phase. Both peripherals are always ready in this configuration.

| Cycle | APB signals | CPU behavior |
|---|---|---|
| T · Setup | PSEL=1, PENABLE=0 | cmd.ready=0. The load stays in EX with address and controls stable |
| T+1 · Access | PSEL=1, PENABLE=1, PREADY=1 | cmd.ready=1. The bridge accepts the request and records the response source |
| T+2 · Response | Previous access complete | MEM receives the data and can forward it to a dependent EX instruction |

RAM skips the APB setup phase. Both paths return data one cycle after **request acceptance**. APB writes take effect during access. Timer reads use the live counter in the response cycle, one tick after access. GPIO reads return bit 0 sampled during access.

### Byte lanes in data RAM

The system is little-endian. SB replicates the low byte across all four lanes. SH replicates the low halfword twice. SW passes the full word. Native byte enables select the lanes to write without a read-modify-write cycle. The masks below run from bit 3 to bit 0.

| Access | Byte mask | Effect |
|---|---|---|
| SB to 0x2001 | 0010 | Update only bits 15 through 8 |
| SH to 0x2002 | 1100 | Update only the upper halfword |
| SW to 0x2000 | 1111 | Write the entire word |

> If the word at 0x2000 is `0x80FF7F01`, reading 0x2002 with LB produces `0xFFFFFFFF`, LBU produces `0x000000FF` and LH produces `0xFFFF80FF`. Forwarding carries the extended value.

Source files · [AreaSoC.scala](../../src/area/scala/AreaSoC.scala) · [DirectApbBridge.scala](../../src/bus/scala/DirectApbBridge.scala)

## 06  Memory map and JTAG loading

### Allocation of the eight BSRAM blocks

| Use | Organization | Physical implementation |
|---|---|---|
| Instruction RAM | 8 KiB, 2,048 × 32 | Four SP blocks. Fetch and JTAG take turns using one synchronous port |
| Data RAM | 4 KiB, 1,024 × 32 | Two 16-bit SP blocks in parallel, with independent byte writes |
| Integer RF | Two identical 32 × 32 copies | Two SDPB blocks, each with one read port. Both receive the same writes |

There are no caches. The CPU data bus cannot read instruction RAM directly. Place program data, the stack and constants accessed by loads in data RAM. Check physical capacity and the linker script whenever you change the PC width.

### Addresses for software

| Address | Access | Function |
|---|---|---|
| `0x00000000–0x00001FFF` | Fetch, JTAG read/write | Instruction RAM. Reset starts at 0 |
| `0x00002000–0x00002FFF` | Data and JTAG read/write | Data RAM. Bits 11 through 2 select the word |
| `0xE0000000` | Write any word | Clear and start the timer. It increments on the next cycle |
| `0xE0000018` | Read only | 32-bit cycle count. Wraps every 159.07 seconds at 27 MHz |
| `0xF0000000` | Read only | GPIO input bit 0, tied low on this board |
| `0xF0000004` | Read/write | GPIO output bit 0. The board drives `LED = ~gpio_write` |
| `0xF0000008` | Read/write | Output enable bit 0. The board LED ignores this signal |

**Address aliases exist.** Data RAM matches `(addr & 0x80003000) == 0x2000`. APB selects windows with a top nibble of D, E or F and uses bits 4 through 2 to select the register. Window D is reserved. Use the listed addresses with natural alignment and 32-bit peripheral accesses. Unmapped accesses may not raise an error. Some reads may return stale RAM data.

### How JTAG takes ownership of RAM

USER1 shifts control or data through a 33-bit register. The loader asserts `loaderHold` to hold the CPU in reset and take exclusive control of both RAMs. It can then write and verify whole words. On release, the CPU restarts at address 0. USER2 reports eight status bits. From bit 7 to bit 0 they are reserved, read mode, write mode, hold, busy, bus error, address error and overflow.

> The default loader checks word alignment but omits full bounds checks. Machine-mode CSRs use `noException`. External and timer interrupts are tied low. Use legal instructions, keep jumps in instruction RAM and align data accesses naturally. Do not rely on bounds traps or automatic splitting of misaligned transfers.

Source files · [Instruction RAM](../../src/memory/scala/MuraxInstructionDualPort.scala) · [Data RAM](../../src/memory/scala/MuraxDataSp4k.scala) · [Timer](../../src/area/scala/MuraxCompactTimer.scala) · [top.v](../../src/board/tangnano4k/rtl/top.v)

## 07  Performance and FPGA utilization

**Build configuration** These figures use the default V4.8.58 build on the `area` branch. The target is GW1NSR-LV4CQN48PC6/I5. Gowin Education 1.9.11.03 used option 2 for both placement and routing. The default RTL matches the release artifact byte for byte.

### Benchmark results

| Benchmark | Cycles | Retired | IPC | Per MHz | At 27 MHz | At 27.414 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark, 1 iteration | 260,113 | 250,881 | 0.9645 | 3.8445 | 103.80 | 105.39 |
| Dhrystone, 100 runs | 38,215 | 36,213 | 0.9476 | 1.4893 | 40.21 | 40.83 |

CoreMark reports iterations per second and Dhrystone reports DMIPS. IPC is retired instructions divided by cycles. The respective scores per MHz are `10⁶ / 260113` and `100 × 10⁶ / (38215 × 1757)`. Multiply by the clock frequency in MHz for the estimated score.

Both RTL simulations reported zero for `raw` and `dspRaw`. Cycle counts exceeded retired instructions by 9,232 and 2,002 respectively. These totals do not show how many cycles were lost to branches. The single CoreMark iteration falls short of the official 10-second requirement. **The scores are projections. V4.8.58 has not been tested on the board.**

### Synthesis and place-and-route results

| Resource | CPU, synthesized | Full SoC, routed | Device use |
|---|---:|---:|---:|
| LUTs | 489 | 695 | — |
| Flip-flops | 102 | 231 | 7% |
| ALU cells | 42 | 77 | — |
| Logic (LUT + ALU) | 531 | 772 | 17% |
| CLS | — | 552 | 24% |
| BSRAM blocks | 2 | 8 | 80% |
| DSP blocks | 2 | 2 | 25% |

The synthesized design uses 694 LUTs. The CPU accounts for 489, JTAG for 113, SoC interconnect and peripherals for 89, and board logic for 3. The routed design uses 695 LUTs. Each forwarding selector uses 32 LUTs and the tag comparators use 9 in total. ALU counts refer to FPGA arithmetic cells.

### Timing and verification

The board clock is **27 MHz** and global **Fmax is 27.414 MHz**. Worst setup and hold slack are +0.023 ns and +0.558 ns, with zero failing endpoints. The worst setup path runs from data RAM DO[7] to instruction RAM AD[13]. At 27 MHz the falling-edge RF write port has a nominal half-cycle budget of 18.52 ns.

[Version report](official_v4858.md) · [Regression results, 37/37 passed](regression_v4858.json) · [LUT breakdown](lut_v4858.csv) · [Version history](../benchmark_reports/area_performance.md) · [Release RTL](../../dist/V4.8.58/MuraxJtag.v)
