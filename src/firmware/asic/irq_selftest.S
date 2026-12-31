/* AsicNano PC13. The diagnostic top loops GPIO write-enable back to IRQ.
 * On the unmodified board with no external source, expect NO_IRQ (1).
 * USER1 reads eight words at 0x2000 after the CPU publishes status last.
 */
    .option norvc
    .section .text.start,"ax",@progbits
    .globl _start
_start:
    j init

    .org 0x20
    .globl irq_vector
irq_vector:
    /* t3-t6 are reserved for the handler. s3 and s11 are shared counts. */
    lui t4, 0xf0000
    lw t3, 0(t4)
    sw zero, 8(t4)          /* deassert before MRET */
    beqz t3, bad_source
    addi s11, s11, 1
    bne s3, s4, bad_entry
    addi s3, s3, 1
    bne s3, s9, bad_entry
    lw t5, 0(t4)
    bnez t5, stuck
    .word 0x30200073        /* MRET */

    .org 0x1040             /* exercise the high bit of the 13-bit EPC */
init:
    lui s0, 2
    lui s1, 0xf0000
    sw zero, 8(s1)
    sw zero, 4(s1)
    li s2, 1
    li s3, 0                /* entries */
    li s4, 0                /* continuation instructions executed */
    li s5, 1024
    li s6, 0                /* checksum */
    li s7, 0x8000
    li s8, -1
    li s9, 0                /* requests */
    li s10, 0               /* verified low samples after return */
    li s11, 0               /* verified high samples in handler */
again:
    addi s9, s9, 1
    sw s2, 8(s1)
    slli t0, s2, 15
after_shift:
    addi s4, s4, 1
    bne s3, s9, no_irq
    bne s4, s9, bad_return
    bne t0, s7, bad_result
    add s6, s6, t0
    lw t1, 0(s1)
    bnez t1, stuck
    addi s10, s10, 1

    addi s9, s9, 1
    sw s2, 8(s1)
    mulh t0, s8, s2
after_mulh:
    addi s4, s4, 1
    bne s3, s9, no_irq
    bne s4, s9, bad_return
    bne t0, s8, bad_result
    add s6, s6, t0
    lw t1, 0(s1)
    bnez t1, stuck
    addi s10, s10, 1
    bltu s9, s5, again
    bne s11, s5, bad_source
    bne s10, s5, stuck
    li t1, 0xfffe00         /* 512 * (32768 - 1) */
    bne s6, t1, bad_result
    li t6, 0
    j finish
no_irq:
    li t6, 1
    j finish
bad_source:
    li t6, 2
    j finish
bad_entry:
    li t6, 3
    j finish
stuck:
    li t6, 4
    j finish
bad_return:
    li t6, 5
    j finish
bad_result:
    li t6, 6
finish:
    lui s0, 2
    lui s1, 0xf0000
    sw zero, 8(s1)
    sw s9, 4(s0)
    sw t6, 8(s0)
    sw s3, 12(s0)
    sw s4, 16(s0)
    sw s11, 20(s0)
    sw s10, 24(s0)
    sw s6, 28(s0)
    lui t0, 0x80000
    or t0, t0, t6
    sw t0, 0(s0)
    j .

    /* Fill the linker-reserved result block with zeros on every reload. */
    .section .rodata,"a",@progbits
    .word 0
