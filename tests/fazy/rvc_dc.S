#include "riscv_test.h"
RVTEST_CODE_BEGIN
    .option rvc
    li gp, 1
    c.li a0, 0
    bnez a0, failed
    c.li a1, 1
    .option norvc
    addi t2, zero, 1
    .option rvc
    bne a1, t2, failed
    c.li a0, -3
    c.mv a1, a0
    c.and a0, a0
    c.or a0, a0
    bne a0, a1, failed
    c.sub a0, a0
    bnez a0, failed
    li gp, 2
    c.mv a0, a1
    c.andi a0, 0
    bnez a0, failed
    c.nop
    c.slli a1, 1
    .option norvc
    addi t2, zero, -6
    .option rvc
    bne a1, t2, failed
    c.li a1, -1
    c.slli a1, 31
    li t2, 0x80000000
    bne a1, t2, failed
    li gp, 3
    li sp, 0x2000
    c.mv a0, sp
    li a1, 0x89abcdef
    c.swsp a1, 64(sp)
    c.lw a2, 64(a0)
    bne a1, a2, failed
    c.sw a1, 68(a0)
    c.lwsp a2, 68(sp)
    bne a1, a2, failed
    c.j done
failed:
    RVTEST_FAIL
done:
    RVTEST_PASS
RVTEST_CODE_END
