package vexriscv.demo

import spinal.core._

// Native and RV32C share the field drivers. Quadrant 3 only drives native.
// Keep the exact expansion of the upstream RV32 integer profile, including
// its reserved encodings, so the same instruction can feed IRQ and debug.
private class FazyRvc(i: Bits, native: Bits, banks: Bits, half: Bool) extends Area {
    def gate(en: Bool, field: Bits) = field & B((field.getWidth-1 downto 0) -> en)
    val key = i(1 downto 0) ## i(15 downto 13)
    val a = i(11 downto 7)
    val b = i(6 downto 2)
    val x = B"01" ## i(9 downto 7)
    val y = B"01" ## i(4 downto 2)
    val spn = key === 0 && i(12 downto 2).orR
    val lw = key === 2
    val sw = key === 6
    val addi = key === 8
    val jump = key === 9 || key === 13
    val li = key === 10
    val sp = key === 11 && a === 2
    val lui = key === 11 && a =/= 2
    val alu = key === 12
    val rr = alu && i(11) && i(10)
    val andi = alu && i(11) && !i(10)
    val right = alu && !i(11)
    val branch = key === 14 || key === 15
    val left = key === 16
    val lwsp = key === 18
    val reg = key === 20
    val brk = reg && i(12 downto 2) === B"10000000000"
    val fastRead = sys.env.getOrElse("VEX_RVC_RF25", "0") == "1"
    // Each bank can test its own CR source field before the halfword mux.
    def noB = Mux(half, !banks(22 downto 18).orR, !banks(6 downto 2).orR)
    val jr = reg && (if (fastRead) noB else !b.orR) && !brk
    val mv = reg && (if (fastRead) !noB else b.orR)
    val swsp = key === 22
    val link = key === 9 || (jr && i(12))
    val store = sw || swsp
    val load = lw || lwsp
    val imm = spn || addi || li || sp || (alu && !rr) || left
    val op = rr || mv
    val valid = imm || op || load || store || branch || jump || jr || lui || brk
    val opcode = (jump || jr || branch || brk) ## (!load && !imm && valid) ##
      (lui || imm || op || brk) ## jump ## (lui || jump || jr) ## valid ## valid

    val rd = gate(spn || lw, y) | gate(addi || li || (key === 11) || left || lwsp || mv, a) |
      gate(alu, x) | gate(sw, i(11 downto 10) ## i(6) ## B"00") |
      gate(swsp, i(11 downto 9) ## B"00") |
      gate(branch, i(11 downto 10) ## i(4 downto 3) ## i(12)) | link.asBits.resize(5)
    // C.MV reads x0. C.EBREAK already has a == 0.
    def useA = if (fastRead) addi || sp || left || (reg && (i(12) || noB))
               else addi || sp || left || jr || (mv && i(12))
    val rs1 = gate(spn || lwsp || swsp, B"00010") | gate(lw || sw || alu || branch, x) |
      gate(useA, a)
    val f3 = (right || andi || (rr && (i(6) || i(5)))) ##
      (load || store || andi || (rr && i(6))) ##
      (left || right || andi || (rr && i(6) && i(5)) || (key === 15))
    val sign = i(12)
    val high = gate(addi || li || andi, B((6 downto 0) -> sign) ## b) |
      gate(spn, B"00" ## i(10 downto 7) ## i(12 downto 11) ## i(5) ## i(6) ## B"00") |
      gate(sp, B((2 downto 0) -> sign) ## i(4 downto 3) ## i(5) ## i(2) ## i(6) ## B"0000") |
      gate(lw || sw, B"00000" ## i(5) ## i(12) ## B"00000") |
      gate(lw, B"0000000" ## i(11 downto 10) ## i(6) ## B"00") |
      gate(lwsp, B"0000" ## i(3 downto 2) ## sign ## i(6 downto 4) ## B"00") |
      gate(swsp, B"0000" ## i(8 downto 7) ## sign ## B"00000") |
      gate(branch, B((3 downto 0) -> sign) ## i(6 downto 5) ## i(2) ## B"00000") |
      gate(sw || rr, y).resize(12) | gate(swsp || left || right || mv, b).resize(12) |
      ((right && i(10)) || (rr && !i(6) && !i(5))).asBits.resize(12).rotateLeft(10) |
      brk.asBits.resize(12)
    val upper = gate(lui, B((14 downto 0) -> sign) ## b) |
      gate(jump, sign ## i(8) ## i(10 downto 9) ## i(6) ## i(7) ## i(2) ##
        i(11) ## i(5 downto 3) ## B((8 downto 0) -> sign))
    // JAL/JALR/B encode 10/11/01. Keep the original all-zero
    // expansion of reserved quadrants on its legacy load path.
    val control = (jump || jr) ## (branch || jr) ## right ## (left || (right && i(10))) ##
      (load || (!valid && i(1 downto 0) =/= 3)) ## store ##
      (imm || op || lui || jump || jr || load)
    // Actual RF addresses have no scattered immediate bits. Unused
    // source ports may read another register, but zero operands (LI,
    // MV and BEQZ/BNEZ) must still select x0. An illegal zero expansion
    // retains x0 for both the source and the destination.
    val tiny = lw || sw || alu || branch
    val stack = spn || lwsp || swsp
    val readA = gate(tiny, x) | gate(stack, B"00010") |
      gate(addi || sp || left || jr || (reg && i(12)), a)
    val readB = gate(sw || rr, y) | gate(swsp || mv, b)
    val dest = gate(spn || lw, y) | gate(addi || li || (key === 11) || left || lwsp || mv, a) |
      gate(alu, x) | link.asBits.resize(5)
    val rfFields = (native(24 downto 15) ## native(11 downto 7)) | (readB ## readA ## dest)
    val expanded = native | ((upper | (high ## rs1 ## f3)) ## rd ## opcode)

    // Low immediate bits go straight to the operand and PC selectors.
    // SW and LW share the same scaled offset. The split native fields
    // are selected independently of the compressed register indices.
    val nativeLow = Mux(native(5) && !native(2), native(11 downto 7), native(24 downto 20))
    val immediate = nativeLow | gate(lw || sw, i(11 downto 10) ## i(6) ## B"00") |
      gate(swsp, i(11 downto 9) ## B"00") |
      gate(branch, i(11 downto 10) ## i(4 downto 3) ## sign) |
      gate(spn, i(11) ## i(5) ## i(6) ## B"00") |
      gate(sp, i(6) ## B"0000") | gate(lwsp, i(6 downto 4) ## B"00") |
      gate(addi || li || andi || left || right, b) |
      gate(lui, B((4 downto 0) -> sign)) |
      gate(jump, i(11) ## i(5 downto 3) ## sign)
}
