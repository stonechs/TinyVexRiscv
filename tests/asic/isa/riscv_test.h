/* Minimal unprivileged AsicNano execution environment, no ECALL/tohost. */
#ifndef ASICNANO_RISCV_TEST_H
#define ASICNANO_RISCV_TEST_H
#define RVTEST_RV32U
#define TESTNUM gp
#define RVTEST_CODE_BEGIN \
    .section .text.start,"ax",@progbits; .globl _start; _start: li TESTNUM, 0;
#define RVTEST_PASS li t0, 0x80000000; j asic_report;
#define RVTEST_FAIL li t0, 0x80000001; j asic_report;
#define RVTEST_CODE_END \
    asic_report: li t1, 0x2000; sw TESTNUM, 8(t1); sw t0, 0(t1); 99: j 99b; \
    .pushsection .rodata; .word 0; .popsection;
#define RVTEST_DATA_BEGIN .balign 16; .global begin_signature; begin_signature:
#define RVTEST_DATA_END .global end_signature; end_signature:
#endif
