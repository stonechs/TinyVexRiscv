# AsicNano development retrospective — From Murax to 181 CPU CLSs

[中文版](AsicNano_development_retrospective.md) · **English**

2026-12-29 · Through [AsicNano V6.0.34](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34) · Release commit `9df2ee1e`

We removed the DSP block. We even dropped the multiply instructions for a while. Why did the CPU suddenly need 69 more flip-flops?

That was the first puzzle we faced after branching AsicNano from Fazy. Accounting for those 69 flip-flops (FFs) led us to question which values really had to coexist. The shifter could use the writeback register. Multiplication could run without keeping the entire 64-bit product. Fetch could wait for a free cycle on the integer adder. Eventually we found we could leave the instruction being executed right at the output of instruction RAM.

By V6.0.34 we had restored all four multiply instructions. Division and remainder still run in software. The three-stage CPU uses **52 FFs, 294 LUTs, 32 ALUs and zero DSP cores**. Its logic occupies **181 Gowin logic sites (CLSs)** in the routed design, nine below our target of 190. The entire system on chip (SoC) occupies **331 CLSs**.

We kept the speedup from reverse shifts and passed static timing analysis at **25 MHz**. The board PLL is still set to 27 MHz. Six setup violations remain at that frequency, so the released bitstream is for experiments only.

## 1. From upstream VexRiscv to a working system

The repository records the origin of the Scala sources and build files in its [SpinalHDL/VexRiscv snapshot](../src/upstream/vexriscv/UPSTREAM.md), taken from [`baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). Our own version history begins with the Murax board port. The common ancestors in Git trace the lineage through **area V4.8.44 → the source reorganization after Fazy V5.0.29 → AsicNano V6**. The branches have since evolved independently.

### V1–V3. Building tests that could catch a broken CPU

The [first Murax build](legacy_reports/build_report.md) used the default CPU plugins, 8 KiB of on-chip RAM and the LED/UART demo firmware on a Tang Nano 4K. We took it through RTL generation, synthesis, placement, routing and bitstream generation. The design occupied 1,431 CLSs and reported an Fmax of 39.174 MHz. Peripherals, memory organization, the instruction set and timing constraints all changed later. Crediting the entire drop to 331 CLSs to CPU optimization would overstate what the core alone achieved.

- **V1.** The initial commit [`12bfe6fa`](https://github.com/stonechs/TinyVexRiscv/commit/12bfe6fa) used a two-stage pipeline with forwarding and a direct data bus. Software handled multiplication and division. RTL tests already checked back-to-back loads, dependent adds, JTAG downloads and Dhrystone. [V1.0.1](legacy_reports/v1.0.1.md) used a synchronous register file and removed the fetch injection stage. [V1.1](legacy_reports/v1.1.md) dropped the UART from the JTAG build while retaining JTAG program loading and result readback.
- **V2.** We [removed forwarding](legacy_reports/v2.0.md) and then [restored it](legacy_reports/v2.1.md). [V2.2](legacy_reports/official_harvard.md) separated instruction and data RAM and adopted a three-stage pipeline with a synchronous register file. [V2.3](legacy_reports/official_v23.md) settled on 8 KiB of instruction RAM and 4 KiB of single-port data RAM. During stalls, a prediction request could issue only when decode actually advanced. That distinction mattered again later in fetch. An address on the bus tells us little on its own about whether the CPU has accepted a new instruction.
- **V3.** We kept full load forwarding. [V3.1](legacy_reports/official_v31.md) computed the carry and upper-address match for bus decoding in parallel and blocked new requests while the JTAG loader was active. SoC Fmax rose from 25.039 to 27.262 MHz. We needed a machine that could sustain forwarding at speed and still stop safely for program loading.

### V4–V5. Making use of the FPGA's hard blocks

On the area branch we shared the fetch adder, reused carry information for comparisons and [ran multiplication and shifts through the same DSP](v4_reports/official_v46.md). [V4.5.2](v4_reports/board_v452.md) records a successful SRAM programming and verification run on the Tang Nano 4K. By [V4.8.20](v4_reports/official_v4820.md), SpinalHDL generated the entire SoC directly. That removed the dependency on older CPU Verilog and post-generation patches. We could now rebuild alternatives from one Scala source tree and compare changes individually.

[V4.8.29](v4_reports/official_v4829.md) introduced a clocking choice that would matter much later. Both register file copies wrote on the falling edge and read synchronously on the rising edge. This saved 32 writeback data bits and two match flags. The operation we moved here was the **register file write**. We moved **instruction RAM fetch** to the falling edge in V6.0.24. The first change addressed data dependencies, the second instruction storage.

[Fazy V5.0.0](fazy_reports/fazy_v5.0.0.md) branched from [area V4.8.44](v4_reports/official_v4844.md) at `d1f50b95`. We rebuilt the unchanged RTL as a baseline. The area branch used forwarding to sustain consecutive issue, while Fazy prioritized FPGA footprint. [V5.0.11](fazy_reports/fazy_v5.0.11.md) removed MEM→EX forwarding, stalling and rereading the register file on a read-after-write (RAW) dependency. Both designs could still issue one ordinary instruction per cycle in the absence of hazards.

| Branch point, default configuration | CPU LUT / FF / ALU | SoC LUT / FF / ALU | SoC DSP cores | SoC CLS | SoC Fmax (MHz) |
|---|---:|---:|---:|---:|---:|
| area V4.8.44 | 599 / 137 / 45 | 963 / 267 / 50 | 2 | 605 | 27.820 |
| [Fazy V5.0.29](fazy_reports/fazy_v5.0.29.md) | 290 / 66 / 43 | 501 / 196 / 79 | 2 | 399 | 30.878 |
| [AsicNano V6.0.0](asic_baseline.md) | 426 / 135 / 43 | 693 / 265 / 79 | 0 | 483 | 30.342 |

Gowin counts Fazy's single `MULT36X36` primitive as two DSP cores in its SoC report. The result registers also live inside the hard block. AsicNano branched at `9cd70778`, after V5.0.29 (`77683b7a`). We wanted to minimize the logic that a future ASIC would have to implement with standard cells, while keeping the FPGA as our verification platform. Removing the DSP exposed just how much arithmetic and storage it had provided.

## 2. V6.0.0–V6.0.7. Accounting for 69 extra flip-flops

An [inventory of the routed netlists](asic_baseline.md) identified 65 FFs with matching names in both designs. The remaining differences account for all 69 extra FFs.

| Function | Change in CPU FFs | Why the design needed it |
|---|---:|---|
| Intermediate shift result | +32 | A one-bit-per-cycle shifter must retain the previous step |
| EX→MEM writeback data | +32 | Arithmetic results, addresses and shift results must survive a clock edge |
| Counter and running flag | +6 | Track progress and distinguish the first cycle from subsequent iterations |
| DSP result select | −1 | Removing the hard block freed this bit |
| **Total** | **+69** | **66 → 135 FFs** |

### Do both 32-bit values ever have to be live at once?

The answer in [V6.0.1](asic_reports/asic_v6.0.1.md) depended on the write enable. When the preceding instruction can retire, it writes the register file on the falling edge. The next rising edge is then free to capture a partial shift result. If an earlier load is waiting for data, MEM holds its state and the shifter in EX stops as well.

During iteration, the writeback word holds the intermediate result with MEM valid clear. Only the last step makes the result eligible to retire. This protects a pending write and keeps partial results out of the register file.

That saved 32 FFs. Restoring multiplication brought back almost exactly the same problem.

| Version | Change | CPU LUT / FF / ALU | SoC LUT / FF / ALU | SoC CLS | Fmax MHz |
|---|---|---:|---:|---:|---:|
| [V6.0.1](asic_reports/asic_v6.0.1.md) | Shifter shares the writeback word | 432 / 103 / 43 | 695 / 233 / 79 | 466 | 30.233 |
| [V6.0.2](asic_reports/asic_v6.0.2.md) | Restore MUL, MULH, MULHSU and MULHU | 531 / 135 / 76 | 797 / 265 / 113 | 549 | 27.303 |
| [V6.0.3](asic_reports/asic_v6.0.3.md) | Keep one accumulator word | 563 / 103 / 76 | 830 / 233 / 113 | 559 | 30.643 |
| [V6.0.4](asic_reports/asic_v6.0.4.md) | Reuse the integer add/subtract chain | 572 / 103 / 43 | 840 / 233 / 79 | 537 | 27.536 |
| [V6.0.5](asic_reports/asic_v6.0.5.md) | Combine multiply and shift feedback | 440 / 103 / 43 | 702 / 233 / 79 | 462 | 27.159 |
| [V6.0.6](asic_reports/asic_v6.0.6.md) | Move shifting into the feedback path | 350 / 103 / 43 | 606 / 233 / 79 | 455 | 27.119 |
| [V6.0.7](asic_reports/asic_v6.0.7.md) | Skip leading zeros for low-half products | 360 / 103 / 43 | 617 / 233 / 79 | 454 | 27.059 |

### If a multiply returns half the product, why store both halves?

MUL returns the low 32 bits. We can scan the multiplier from the most significant bit down, shift the accumulator left and conditionally add the other operand. Any bits that overflow at the top can be discarded. For a high-half product we work from the least significant bit up, shifting out low bits as soon as they cease to matter, retaining the carry and handling the sign. Both directions can use the same writeback word.

V6.0.3 saved 32 FFs but added 32 LUTs and cost the SoC another 10 CLSs. Saving storage had introduced more selection logic at the inputs and in the feedback path. We handed multiply addition and subtraction to the existing integer ALU, then redesigned operand selection and the shift of the previous result together. From V6.0.4 to V6.0.6 we finally saved **222 CPU LUTs**. It would have been easy to abandon the idea after the first synthesis run.

The next clue came from the program itself. The [V6.0.7 instruction profile](asic_reports/asic_v6.0.7.md) showed that in 8,236 of the 9,468 MUL instructions in our short CoreMark run, the first operand was between 0 and 127. After processing the top bit in the first cycle, we could skip a run of zeros just by changing the next bit index. Low-half multiplication takes 8, 16 or 32 cycles. High-half multiplication takes 33 cycles in the final design. Ten extra CPU LUTs saved 209,312 CoreMark cycles. That Dhrystone run executed no multiplies, so its cycle count stayed exactly the same.

## 3. V6.0.8–V6.0.16. Scheduling one carry chain

[V6.0.8](asic_reports/asic_v6.0.8.md) handed fetch address calculation to the integer adder. The default 8 KiB instruction space needs only 11 word-address bits. Removing the dedicated incrementer cut the CPU's ALU count from 43 to 32. Could consecutive instructions now need the same carry chain at the same time?

The pipeline diagram alone can be misleading. In the [cycle-by-cycle Dhrystone trace](asic_reports/asic_v6.0.9.md), `0x360` and `0x364` are independent ADDI instructions. The table aligns the two builds by instruction and stage because the absolute cycle numbers differ.

| Event | V6.0.8 | V6.0.9 |
|---|---|---|
| `0x360` enters MEM | Cycle 13, with `0x364` in EX | Cycle 14, with EX idle and the adder generating fetch address `0x368` |
| `0x364` executes | Cycle 13 | Cycle 15 |

EX and MEM really did overlap in the old design. V6.0.9 gave each ordinary instruction one EX cycle followed by one MEM cycle. The next instruction enters EX only once its predecessor leaves MEM. A multicycle multiply or shift extends EX, and a load waiting for a response extends MEM.

Once that rule was enforced, we could safely remove two 5-bit register-index comparators, source-use checks and the associated RAW stall logic. The CPU went from 371 to 353 LUTs and the SoC from 444 to 435 CLSs.

**The throughput cost showed up in both benchmarks.** From V6.0.7 to V6.0.9, CoreMark/MHz fell from 1.315959 to 1.054608 and DMIPS/MHz from 1.156437 to 0.721103. Fazy's schedule still has an advantage where FPGA throughput matters. AsicNano accepted a two-cycle minimum to make the adder's availability predictable and the control logic simpler.

### Applying the same lifetime analysis to the PC, immediates and counter

- [V6.0.10](asic_reports/asic_v6.0.10.md) let MEM continue to use fields already present in the instruction, cutting CPU FFs from 104 to 95.
- [V6.0.11](asic_reports/asic_v6.0.11.md) replaced two 11-bit PCs for fetch and EX with one 11-bit base, two upper bits and a prefetch flag. The PC state shrank from 22 to 14 bits, bringing the CPU to 87 FFs.
- [V6.0.12](asic_reports/asic_v6.0.12.md) and [V6.0.13](asic_reports/asic_v6.0.13.md) borrowed bits from the writeback word and multiply/shift counter according to instruction type. CPU FF counts fell to 77 and then 72.
- [V6.0.14](asic_reports/asic_v6.0.14.md) held the current address for branches, JAL, JALR and AUIPC. That eliminated the logic that subtracted one word after prefetch to recover the current PC. Some instructions now needed an extra fetch cycle. Changes to [low immediate selection](asic_reports/asic_v6.0.15.md) and [upper-bit and feedback storage](asic_reports/asic_v6.0.16.md) brought the CPU to 66 FFs.

The CPU had matched Fazy's FF count with no DSP. A new cost was becoming apparent. Each additional use for a register could require yet another selector in front of it.

## 4. V6.0.17–V6.0.23. Why we reverted the 248-LUT design

A target of 250 CPU LUTs once seemed like a good measure of progress. [V6.0.17](asic_reports/asic_v6.0.17.md) used 304. [V6.0.18](asic_reports/asic_v6.0.18.md) brought that down to 271 by using more dedicated multiplexers. [V6.0.19](asic_reports/asic_v6.0.19.md) reached 249. Meanwhile, SoC occupancy climbed from **402 to 412 to 413 CLSs**. Gowin's dedicated MUXes impose placement constraints on adjacent LUTs. Removing a LUT does little for occupancy if the rest of its CLS is still needed.

[V6.0.20](asic_reports/asic_v6.0.20.md) widened the scope to memory writes and the loader. CPU usage rose by 5 LUTs, yet the SoC saved 21 LUTs and 5 CLSs. The next two versions gave us a particularly clear choice.

| Default configuration | CPU LUT | SoC LUT | SoC CLS | Nangate45 CPU GE | SAED32/28 CPU GE |
|---|---:|---:|---:|---:|---:|
| [V6.0.21](asic_reports/asic_v6.0.21.md) | 252 | 480 | 406 | 1,885 | 1,785 |
| [V6.0.22](asic_reports/asic_v6.0.22.md) | **248** | **475** | 411 | 1,908 | 1,796 |
| [V6.0.23](asic_reports/asic_v6.0.23.md) | 252 | 480 | **406** | **1,885** | **1,785** |

The table accounts for the register file (RF) separately. V6.0.22 saved another 4 CPU LUTs by rearranging counting and bit selection for multiplies and shifts. The SoC needed 5 more CLSs, and the core logic grew in both standard-cell libraries. We restored the V6.0.21 datapath in V6.0.23. With the entire RF mapped to SAED standard cells, however, V6.0.22 was smaller by 550 gate equivalents (GE). The choice of register file implementation can change the decision.

We tested the rollback as carefully as the optimization. A cycle-by-cycle comparison ran for 100,000 cycles with randomized instruction and data waits. Both versions retired 15,843 instructions and agreed on loads, stores and register writes. From then on we checked functionality and cycle counts first, inspected actual CPU and SoC placement next, and used both standard-cell libraries to check the logic savings. The [earlier design retrospective](AsicNano_design_and_optimization.md) lists the first 24 versions individually.

## 5. V6.0.24. Could we leave the instruction on the RAM output?

This was the largest architectural gain in the second half of the project. We had spent several versions squeezing instruction fields into idle registers. A fresh look at the instruction RAM interface revealed a simpler possibility. **As long as the RAM accepts no new read, its DO pins already hold the current instruction.** Could we wait until the current instruction was ready to commit before issuing the next fetch?

### How an instruction moves through two cycles

| Clock edge | CPU and RAM activity | What must remain valid |
|---|---|---|
| Rising edge into EX | Use the current instruction fields to read the synchronous register file | Current PC and instruction |
| Falling edges during EX | Disable instruction RAM reads throughout multiply and shift iterations and data request stalls | Source register indices, immediate and operation |
| Rising edge into MEM | Latch the result and free the integer adder to compute the sequential or redirect address | Writeback information and the old rs1 value for JALR |
| Falling edge in MEM | Write back when ready. Update the PC and RAM output on an accepted fetch. Hold both while a load waits | The old instruction must commit using its own fields |

The [first experiment](asic_reports/asic6023-iram.md) eliminated a logical 29-bit instruction register. Twelve bits already shared storage with the writeback word and five with the counter. Of the remaining twelve, we still needed one serial carry or fill bit. The physical saving was **29 − 12 − 5 − 1 = 11 FFs**. A larger benefit came from removing 24 writeback selectors and 15 counter selectors that had served those fields.

Changing the fetch edge also eliminated the extra fetch cycles. In the same short CoreMark run, EX still occupied 665,726 cycles and MEM 250,881. The extra fetch count fell from 56,030 to zero. Dhrystone likewise lost all 7,802 extra fetch cycles. We could account for every cycle saved.

### A 14.272 MHz report sent us back to the netlist

The first falling-edge fetch build reported an Fmax of just 14.272 MHz. To meet dedicated MUX pairing rules, the multiply bit-selection tree used a writeback LUT as its I0 input, with the select pin tied to VCC. In that particular route, `wideMux_167` always passed RS1[6] from I1. Writeback bit 22 could never propagate through I0.

After [checking all 16 constant selects](asic_reports/asic6023-iram-sta.md) and excluding the unselected inputs, we saw 17.295 MHz. [Letting Gowin map the tree automatically](asic_reports/asic6023-auto-mux.md) produced 16.832 MHz, saved 21 CLSs relative to the manually constrained design and removed the need to track those 16 instance names. We kept automatic mapping.

The remaining paths between opposite edges needed to be classified by when the destination actually sampled the signal. An instruction arrives on the falling edge in MEM. The register file reads on the very next rising edge, leaving half a cycle for decode and read addresses. A result captured only after EX completes can have a cycle and a half if the instruction remains stable. In the other direction, a change in EX valid may have just half a cycle to reach the next instruction RAM address sample. The [timing constraints](../script/asic/iram_yrx_25.sdc) pair multicycle setup and hold adjustments only for the qualifying endpoints.

After [five rounds of CLS optimization](asic_reports/asic6023-cls5.md), [V6.0.24](asic_reports/asic_v6.0.24.md) brought the CPU from 264 to 211 CLSs and the SoC from 406 to 353. The CPU used 18 more LUTs but 102 fewer dedicated MUXes. Setup slack was only +0.023 ns at 25 MHz. The acceptance clock had also changed from 27 to 25 MHz, so these Fmax figures come from different timing conditions.

## 6. V6.0.25–V6.0.30. Which registers and selectors still earned their place?

[V6.0.25](asic_reports/asic_v6.0.25.md) made the byte-address PC width configurable from 6 to 32 bits. At the default 13 bits, the generated Verilog was byte-for-byte identical to the previous version. At 22 bits, the CPU needed 9 more FFs and 21 more CLSs. The SoC needed 9 more FFs and 26 more CLSs. We kept the PC at 13 bits for all subsequent area and timing comparisons.

Two experiments in this period were particularly easy to misread.

**Moving bitwise logic into MEM.** The [first experiment](asic_reports/asic6025-memshift.md) saved 31 dedicated CPU MUXes but added 19 LUTs. Combining it with a shift feedback change cost another 3 CLSs in the CPU and 6 in the SoC relative to baseline. In [option B](asic_reports/asic6025-reuse.md), the same LUT4s after the adder performed bitwise operations or passed through arithmetic results. All 32 result FFs could sit next to their driving LUTs. Branch equality and the first MUL cycle also shared a grouped zero detector. V6.0.26 finally brought the CPU to 199 CLSs, although the SoC saved only 2. V6.0.27 simplified multiply completion and changed how PC offset selectors paired with ALU inputs, saving 2 more CPU CLSs.

**Applying atto's approach to control bits.** [V6.0.28 combined changes A, B and C](asic_reports/asic6027-ff.md). We removed the fetch startup flag, shared one FF between the multiply/shift top bit and a pending redirect, and used the SoC's existing fetch response valid signal. The first two changes each saved a physical FF. The third changed only which hierarchy owned the signal. That explains why the CPU lost 3 FFs while the whole SoC lost 2. A standalone CPU integration still has to register fetch acceptance on the falling edge and hold the RAM output whenever the request is not accepted.

We can identify every one of the final CPU's **52 FFs** in the routed netlist.

| State | FF | Why it stays |
|---|---:|---|
| Writeback and multiply/shift feedback, split into 30 upper and 2 lower bits | 32 | Hold the result across cycles. The low two bits also retain the byte offset during a load stall |
| PC base | 11 | An 8 KiB byte address with the two always-zero low bits omitted |
| Multiply/shift counter and running flag | 6 | Track the bit index or shift progress and distinguish initialization from iteration |
| Multiply/shift top bit or pending redirect | 1 | The two values have disjoint lifetimes |
| EX and MEM valid bits | 2 | Control execution, retirement and instruction replacement |

V6.0.29 exploited a specific property of MEM. Only a load awaiting its response can stall that stage. The writeback data then comes from the bus, so only the two low address bits need to be held. This let us remove the hold selectors on the upper 30 bits. Together with shared load byte selection and multiply/shift feedback, it brought the CPU below 190 CLSs for the first time. V6.0.30 decoded the operation type directly and combined the subtraction controls earlier, reaching 188 CLSs.

## 7. V6.0.31–V6.0.34. Regaining performance and keeping the area savings

### A left shift by 31 needs just one bit of the input

Consider `SLLI rd, rs1, 31`. Only the top bit of the result can be nonzero, and it comes from the low bit of the input. The original implementation took one cycle to load the word and 31 more to shift it left. Instead, we can clear the accumulator and use the multiplier's existing bit selector to shift that single bit in from the other end. This takes two EX cycles. For an arithmetic right shift of a negative number, we start with all ones.

[Reverse-shift option C](asic_reports/asic6030-rev.md) covers left shifts, logical right shifts and arithmetic right shifts, including their immediate forms. With no external stalls, a shift by N takes **1 + min(N, 32−N) EX cycles plus 1 MEM cycle**. A shift by 16 costs the same in either direction. V6.0.32 sends that case through the reverse path to simplify direction control.

CoreMark still retired 250,881 instructions in V6.0.31, but its cycle count fell from 916,607 to 700,599, a saving of **216,008 cycles**. The CPU grew to 201 CLSs and the SoC to 348. Fmax fell to 19.391 MHz, with 14 setup violations at 25 MHz. At this point only the functional regression had passed.

### One MUX input carries both a false path and a real one

The [writeback reuse experiment](asic_reports/asic6031-reuse.md) showed why it would be unsafe to exclude every path through `wideMux_54/I1`.

| Scenario | What the hardware selects | Timing treatment |
|---|---|---|
| Load data appears to reach the next fetch address through the writeback LUT and feedback input I1 | Fetch requires an idle EX stage. Multiply/shift is idle and the MUX selects I0 | Apply a setup exception only to verified startpoint, through-pin and endpoint combinations |
| A right shift feeds the accumulator back to the ALU through the same LUT and I1 | The instruction stays fixed on a shift, so the writeback LUT passes the accumulator | Keep the feedback check |
| A load writes the register file, or EX valid reaches the instruction RAM address through the adder | Both have reachable capture events | Keep both checks, including the half-cycle limit on the address path |

V6.0.32 retained the shared writeback LUTs. We changed the source of the load select signal, the direction of bit selection for reverse shifts and the test at the 16-bit boundary. We first obtained a reference placement with a 27 MHz constraint, then held those positions fixed and routed at 25 MHz. The result was **196 CPU CLSs and 344 SoC CLSs**, with zero setup or hold violations. Starting placement from scratch at 25 MHz gave 203 and 348 CLSs and 11 setup violations. A reproducible release therefore needed both the reference placement and the build procedure.

### Where the last 15 CPU CLSs went

[V6.0.33](asic_reports/asic_v6.0.33.md) moved 15 LUTs and 2 FFs, fitting PC, immediate and control logic into free slots in occupied CLSs. Seven sites became completely empty and another became exclusive to peripherals. CPU occupancy fell from 196 to 188 CLSs. We had recovered the CPU footprint of V6.0.30 while retaining reverse shifts.

[V6.0.34](asic_reports/asic_v6.0.34.md) moved another 15 LUTs and 9 FFs. Six paired MUXes moved with them. We put pairs of PC flip-flops into sites that already contained two LUTs, moved the running flag and swapped the placement of bits 7 and 5 of the load byte selector. This shortened connections for sign extension and offset fill. Six sites became empty and one more became exclusive to peripherals.

The CPU now occupied **165 exclusive sites + 16 shared sites = 181 CLSs**. The full SoC occupied **331 CLSs**. Both rounds left the RTL logic, ASIC gate counts and benchmark results unchanged.

The [final timing audit](asic_reports/asic6033-timing.md) identified 14 of the 25 detailed paths in the 25 MHz report as paths from the load byte offset back to the fetch address through feedback. The operating conditions for that propagation were mutually exclusive. The [state checks](../tests/asic/feedback_guard.py) covered 10 states and 29 transitions. The [netlist checks](../tests/asic/lane_feedback_guard.py) verified the connections and truth tables of five MUXes and their writeback LUTs. Even with a temporary exception for those paths, a 27 MHz reroute left one violation outside the detailed listing. We had no evidence that the remaining path was false. **The release build omits these additional exceptions.**

| Placement and clock constraint | Reported Fmax (MHz) | Worst setup slack (ns) | Setup / hold violations |
|---|---:|---:|---:|
| V6.0.33, 25 MHz | 26.354 | +0.450 | 0 / 0 |
| **V6.0.34, 25 MHz release build** | **27.635** | **+0.466** | **0 / 0** |
| V6.0.34 final placement, rerouted at 27 MHz | 26.683 | −0.756 | 6 / 0 |
| Same placement, rerouted at 27 MHz with a temporary exception | 27.777 | −0.585 | 1 / 0 |

The last row is worth keeping. Reported Fmax exceeds the target frequency, yet a setup violation remains. Acceptance depends on the full violation counts and worst slack under the target constraints. The summary frequency alone or the first 25 detailed paths can both give the wrong impression.

## 8. Measuring the outcome

V6.0.2 provides a useful functional starting point. It already executed all four Zmmul instructions without a DSP. By V6.0.34, **CPU LUTs fell from 531 to 294 (−44.6%), FFs from 135 to 52 (−61.5%) and ALUs from 76 to 32 (−57.9%)**. SoC LUTs, FFs and ALUs fell from 797 / 265 / 113 to 521 / 180 / 67. SoC occupancy fell from 549 to 331 CLSs (−39.7%).

These figures include changes to the architecture, peripherals, mapping, constraints and placement. We did not audit CPU placement in the early builds with the same method, so the CLS comparison for this interval covers the SoC only.

### FPGA resources after routing

Starting with the [V6.0.23 placement and MUX audit](asic_reports/asic6023-iram.md), we can report the CPU and the full SoC separately. Every pair below is **CPU / SoC**. The default configuration uses a 13-bit PC, IRQs and bounds checking disabled, RV32I + Zmmul, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer and a JTAG loader. We targeted the GW1NSR-LV4CQN48PC6/I5 with Gowin Education 1.9.11.03.

| Resource | V6.0.23 | V6.0.24 | V6.0.34 | V6.0.23 → V6.0.34 |
|---|---:|---:|---:|---:|
| **CLS** | 264 / 406 | 211 / 353 | **181 / 331** | **−83 / −75** |
| LUT | 252 / 480 | 270 / 497 | 294 / 521 | +42 / +41 |
| FF | 66 / 193 | 55 / 182 | 52 / 180 | −14 / −13 |
| ALU | 32 / 67 | 32 / 67 | 32 / 67 | 0 / 0 |
| Dedicated MUX | 239 / 263 | 137 / 161 | 98 / 122 | −141 / −141 |
| LUT + ALU + MUX | 523 / 810 | 439 / 725 | 424 / 710 | −99 / −100 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 2 / 8 | 0 / 0 |

Ordinary CPU resource counts come from the `system_cpu` synthesis hierarchy. We count dedicated MUX instances in the netlist and estimate CPU CLS usage by counting distinct sites in the [routed placement audit](../script/asic/cls_audit.py). The Gowin SoC total already includes the CPU. Each shared site counts once toward CPU occupancy. Five SoC sites in the final build could not be attributed to a hierarchy. Summing LUTs, ALUs and MUXes helps track how mapping changes, but there is no fixed conversion from that sum to CLSs or GE.

### Which workloads recovered their performance?

We report only the Zmmul `-O3` single-iteration CoreMark run and 100 iterations of Dhrystone. The data come from the [early results by phase](AsicNano_design_and_optimization.md), the [falling-edge fetch comparison](asic_reports/asic_v6.0.24.md) and the [reverse-shift comparison](asic_reports/asic_v6.0.31.md). These short SoC RTL simulations show the trend across milestones. To isolate a particular change, we compare adjacent versions running identical firmware.

| Milestone | CoreMark cycles | CoreMark/MHz | Dhrystone cycles | DMIPS/MHz |
|---|---:|---:|---:|---:|
| V6.0.7, early MUL completion | 759,902 | 1.315959 | 49,216 | 1.156437 |
| V6.0.8, shared fetch adder | 931,969 | 1.072997 | 76,425 | 0.744720 |
| V6.0.9–13, fixed two-cycle schedule | 948,220 | 1.054608 | 78,928 | 0.721103 |
| V6.0.14–23, retain PC when needed | 972,637 | 1.028133 | 81,629 | 0.697242 |
| V6.0.24–30, eliminate extra fetch cycles | 916,607 | 1.090980 | 73,827 | 0.770927 |
| **V6.0.31–34, reverse shifts** | **700,599** | **1.427350** | **73,827** | **0.770927** |

From V6.0.23 to the final build, CoreMark saved 272,038 cycles. That exactly matches the 56,030 cycles saved by fetch and 216,008 saved by shifting. Its score per MHz now exceeds V6.0.7. Dhrystone benefited only from fetch and still trails V6.0.7. Programs dominated by ordinary integer instructions still pay for the two-cycle schedule.

The final runs retired 250,881 and 36,213 instructions respectively. At 25 MHz, the cycle counts project to **35.68 CoreMark and 19.27 DMIPS**. Scaling to the reported Fmax of 27.635 MHz gives 39.44 CoreMark and 21.30 DMIPS. These are projections for engineering comparisons. We did not time the final design on hardware, and the short CoreMark run falls below the duration required for an official score.

### Did the ASIC logic get smaller?

We used Yosys and ABC to map each design into each library, then normalized cell area to that library's two-input NAND gate. Nangate45 uses `NAND2_X1` and SAED32/28 RVT SS uses `NAND2X0_RVT`. The table compares [V6.0.23](asic_reports/asic_v6.0.23.md) with the [final build](asic_reports/asic_v6.0.34.md) in whole gate equivalents, shown as **CPU / SoC**.

| Library and register file implementation | V6.0.23 | V6.0.34 |
|---|---:|---:|
| Nangate45, RF excluded | 1,885 / 3,485 | **1,688 / 3,302** |
| SAED32/28 RVT SS, RF excluded | 1,785 / 3,262 | **1,576 / 3,067** |
| Nangate45, RF mapped to cells | 15,486 / 17,093 | 15,277 / 16,892 |
| SAED32/28 RVT SS, RF mapped to cells | 12,229 / 13,685 | 12,057 / 13,548 |

The RF-excluded rows omit the 32×32-bit register file and its synchronous read ports. The other rows map them to standard cells. Both methods exclude six SP memory macros, GW_JTAG and PLLVR. With the RF excluded, the CPU shrank by about 10.5% in Nangate45 and 11.7% in SAED32/28. When mapped entirely to standard cells, the register file dominates area. Estimating die size will therefore require a concrete register file and memory macro implementation. These results estimate standard-cell logic only. ASIC physical design and timing sign-off remain open.

## 9. Turning an experiment into a reproducible release

The [V6.0.34 release regression](asic_reports/asic_v6.0.34.md) covered multiplication, shifts, memory access, the 13-bit PC configuration, post-route JALR, 1,094 feedback checks and 99 post-route instruction RAM fetch simulations. The release build matched the selected experiment in RTL, timing paths and SDC. The netlist and bitstream also matched after removing their headers.

The [release page](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34) provides a rebuildable project ZIP, an experimental bitstream, two benchmark firmware images, Chinese and English guides and a SHA-256 manifest. To reproduce the results, keep the reference placement, timing constraints and routing options together. The [build and regression commands](asic_reports/asic_v6.0.34.md#复现) document the procedure.

Three habits proved especially useful across these releases.

1. **List the values that must coexist in each cycle.** Sharing the shifter and writeback storage depended on exactly which stages could advance during a load stall. Once we knew that, we could justify removing 32 FFs.
2. **Keep the results that challenge the metric.** Reverting the 248-LUT version showed how a local count can steer a design in the wrong direction. Saving 3 FFs in the CPU but only 2 in the SoC taught us to separate changes in ownership from physical savings.
3. **Make every claim checkable.** Explain the cycles saved, identify the sites freed and name the control condition that blocks a false path. When 27 MHz still fails, ship that limitation with the artifacts.

We started by asking whether we could win back the 69 FFs that appeared when we removed the DSP. We ended with all four multiply instructions restored and 14 fewer general-purpose FFs than the Fazy starting point. The most useful outcome was learning to trace a decision all the way from the cycle in which an instruction needs a bit of state to the physical site that holds it.

## Appendix. Placement and routing results for the last 11 versions

The [earlier resource history](AsicNano_design_and_optimization.md) covers the first 24 versions. The table below uses the default 13-bit PC, placement option 2 and routing option 1. Starting with V6.0.32 we rerouted from a reference placement. CLSs, LUTs and FFs are shown as CPU / SoC. ALUs stayed at 32 / 67, DSP cores at 0 / 0 and BSRAM blocks at 2 / 8. We have kept the failed V6.0.31 timing result in the table.

| Version | Main change | CLS | LUT | FF | Fmax MHz | 25 MHz timing |
|---|---|---:|---:|---:|---:|---|
| [V6.0.24](asic_reports/asic_v6.0.24.md) | Falling-edge fetch | 211 / 353 | 270 / 497 | 55 / 182 | 25.028 | Pass |
| [V6.0.25](asic_reports/asic_v6.0.25.md) | Configurable PC width | 211 / 353 | 270 / 497 | 55 / 182 | 25.028 | Pass |
| [V6.0.26](asic_reports/asic_v6.0.26.md) | Share result logic, zero detection and counter | 199 / 351 | 275 / 505 | 55 / 182 | 25.286 | Pass |
| [V6.0.27](asic_reports/asic_v6.0.27.md) | Multiply termination and PC MUX pairing | 197 / 346 | 276 / 504 | 55 / 182 | 25.987 | Pass |
| [V6.0.28](asic_reports/asic_v6.0.28.md) | Share control registers | 195 / 347 | 277 / 505 | 52 / 180 | 25.028 | Pass |
| [V6.0.29](asic_reports/asic_v6.0.29.md) | Share load and feedback logic | 189 / 338 | 281 / 508 | 52 / 180 | 25.451 | Pass |
| [V6.0.30](asic_reports/asic_v6.0.30.md) | Simplify decode and subtraction control | 188 / 335 | 281 / 510 | 52 / 180 | 25.458 | Pass |
| [V6.0.31](asic_reports/asic_v6.0.31.md) | Reverse shifts | 201 / 348 | 292 / 517 | 52 / 180 | 19.391 | **Fail** |
| [V6.0.32](asic_reports/asic_v6.0.32.md) | Restore timing while retaining writeback reuse | 196 / 344 | 294 / 521 | 52 / 180 | 27.440 | Pass |
| [V6.0.33](asic_reports/asic_v6.0.33.md) | Fill vacant slots in occupied CLSs | 188 / 337 | 294 / 521 | 52 / 180 | 26.354 | Pass |
| [V6.0.34](asic_reports/asic_v6.0.34.md) | Improve PC and load placement | **181 / 331** | **294 / 521** | **52 / 180** | **27.635** | **Pass** |
