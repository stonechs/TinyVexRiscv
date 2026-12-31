#include "riscv_test.h"
RVTEST_CODE_BEGIN
    .balign 4
    .option rvc
    c.nop
    .option norvc
cross:
    auipc a0, 0
    li a1, %lo(cross)
    bne a0, a1, failed
    li gp, 1
    addi a1, x0, 3
    mul a2, a1, a1
    .option rvc
    c.slli a2, 4
    c.srai a2, 2
    c.srli a2, 1
    c.li a3, 18
    bne a2, a3, failed
    li gp, 2
    la ra, target
    ori ra, ra, 1
    c.jalr ra
link:
    j failed
    .balign 4
    c.nop
target:
    la t0, link
    bne ra, t0, failed
    li gp, 3
    .option norvc
    .balign 4
    .2byte 0x0001
    jal ra, next
link4:
    j failed
next:
    la t0, link4
    bne ra, t0, failed
    li gp, 4
    li a0, 4
    .option rvc
loop:
    c.addi a0, -1
    c.bnez a0, loop
    c.beqz a0, ok
failed:
    RVTEST_FAIL
ok:
    RVTEST_PASS
RVTEST_CODE_END
