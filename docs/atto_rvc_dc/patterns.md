# RV32C 输入与输出位串对照

Atto V7.1.17，PC 宽度 13 位，IRQ 关闭。按高位到低位阅读，每四位之间的空格只用于分组。输入 W 是半字交换后的取指窗口，输出 Y 是展开后的 32 位指令。

```text
W 位号   15 14 13 12 11 10  9  8  7  6  5  4  3  2  1  0
变量名    -  -  -  a  b  c  d  e  f  g  h  i  j  k  -  -
```

- 0 和 1 是固定值。输出里出现小写字母时，直接复制输入同名字母所在的位。同一字母出现多次表示扇出，包括符号扩展。
- X 表示无关。输入 X 仅在满足该行模式和附加条件后才可忽略。压缩域 W[31:16] 全部忽略。原生 W[1:0]=11 时 Y=W，始终完整透传。
- A=W[11:7]，B=W[6:2]，N={W[12],W[6:2]}。这些字段也用于判定非零条件。

## 例子 · C.ADDI x5, −3

```text
W[15:0]         000 a bcdef ghijk 01
标准 Y[31:0]    aaaaaaaghijk bcdef 000 bcdef 0010011
Atto Y[31:0]    aaaaaaaghijk bcdef 000 bcdef 001X0XX

W = 0x12F5      000 1 00101 11101 01
Y = 0xFFD28293  111111111101 00101 000 00101 0010011
```

这里 a=W[12] 复制到 Y[31:25]，ghijk=W[6:2] 进入 Y[24:20]。bcdef=W[11:7] 同时进入 rs1 和 rd。Atto 内部一列只在[已核对的使用条件](normal.md)下允许用 X，标准展开列保持规范字。

## 正常整数指令 · 28,460 个半字

|指令|W[15:0]|附加条件|标准 Y[31:0]|Atto 内部 Y[31:0]|
|---|---|---|---|---|
|C.ADD|`1001 bcde fghi jk10`|A≠0 且 B≠0|`0000 000g hijk bcde f000 bcde f011 0011`|`X0XX XX0g hijk bcde f000 bcde f011 X0XX`|
|C.ADDI|`000a bcde fghi jk01`|A≠0 且 N≠0|`aaaa aaag hijk bcde f000 bcde f001 0011`|`aaaa aaag hijk bcde f000 bcde f001 X0XX`|
|C.ADDI16SP|`011a 0001 0ghi jk01`|N≠0|`aaai jhkg 0000 0001 0000 0001 0001 0011`|`aaai jhkg 0000 0001 0000 0001 0001 X0XX`|
|C.ADDI4SPN|`000a bcde fghi jk00`|W[12:5]≠0|`00cd efab hg00 0001 0000 01ij k001 0011`|`00cd efab hg00 0001 0000 01ij k001 X0XX`|
|C.AND|`1000 11de f11i jk01`|—|`0000 0000 1ijk 01de f111 01de f011 0011`|`XXXX XX00 1ijk 01de f111 01de f011 X0XX`|
|C.ANDI|`100a 10de fghi jk01`|—|`aaaa aaag hijk 01de f111 01de f001 0011`|`aaaa aaag hijk 01de f111 01de f001 X0XX`|
|C.BEQZ|`110a bcde fghi jk01`|—|`aaaa ghk0 0000 01de f000 bcij a110 0011`|`aaaa ghk0 0000 01de f000 bcij a110 00XX`|
|C.BNEZ|`111a bcde fghi jk01`|—|`aaaa ghk0 0000 01de f001 bcij a110 0011`|`aaaa ghk0 0000 01de f001 bcij a110 00XX`|
|C.J|`101a bcde fghi jk01`|—|`aecd gfkb hija aaaa aaaa 0000 0110 1111`|`Xecd gfkb hija XXXX XXXa 0000 0110 11XX`|
|C.JAL|`001a bcde fghi jk01`|—|`aecd gfkb hija aaaa aaaa 0000 1110 1111`|`Xecd gfkb hija XXXX XXXa 0000 1110 11XX`|
|C.JALR|`1001 bcde f000 0010`|A≠0|`0000 0000 0000 bcde f000 0000 1110 0111`|`0000 0000 0000 bcde fXXX 0000 1110 01XX`|
|C.JR|`1000 bcde f000 0010`|A≠0|`0000 0000 0000 bcde f000 0000 0110 0111`|`0000 0000 0000 bcde fXXX 0000 0110 01XX`|
|C.LI|`010a bcde fghi jk01`|A≠0|`aaaa aaag hijk 0000 0000 bcde f001 0011`|`aaaa aaag hijk 0000 0000 bcde f001 X0XX`|
|C.LUI|`011a bcde fghi jk01`|A≠0,2 且 N≠0|`aaaa aaaa aaaa aaag hijk bcde f011 0111`|`aaaa aaaa aaaa aaag hijk bcde f011 X1XX`|
|C.LW|`010a bcde fghi jk00`|—|`0000 0hab cg00 01de f010 01ij k000 0011`|`0000 0hab cg00 01de fX10 01ij k000 00XX`|
|C.LWSP|`010a bcde fghi jk10`|A≠0|`0000 jkag hi00 0001 0010 bcde f000 0011`|`0000 jkag hi00 0001 0X10 bcde f000 00XX`|
|C.MV|`1000 bcde fghi jk10`|A≠0 且 B≠0|`0000 000g hijk 0000 0000 bcde f011 0011`|`X0XX XX0g hijk 0000 0000 bcde f011 X0XX`|
|C.NOP|`0000 0000 0000 0001`|—|`0000 0000 0000 0000 0000 0000 0001 0011`|`0000 0000 0000 0000 0000 0000 0001 X0XX`|
|C.OR|`1000 11de f10i jk01`|—|`0000 0000 1ijk 01de f110 01de f011 0011`|`XXXX XX00 1ijk 01de f110 01de f011 X0XX`|
|C.SLLI|`0000 bcde fghi jk10`|A≠0 且 B≠0|`0000 000g hijk bcde f001 bcde f001 0011`|`X0XX XX0g hijk bcde f001 bcde f001 X0XX`|
|C.SRAI|`1000 01de fghi jk01`|B≠0|`0100 000g hijk 01de f101 01de f001 0011`|`X1XX XXXg hijk 01de f101 01de f001 X0XX`|
|C.SRLI|`1000 00de fghi jk01`|B≠0|`0000 000g hijk 01de f101 01de f001 0011`|`X0XX XXXg hijk 01de f101 01de f001 X0XX`|
|C.SUB|`1000 11de f00i jk01`|—|`0100 0000 1ijk 01de f000 01de f011 0011`|`X1XX XX00 1ijk 01de f000 01de f011 X0XX`|
|C.SW|`110a bcde fghi jk00`|—|`0000 0ha0 1ijk 01de f010 bcg0 0010 0011`|`0000 0ha0 1ijk 01de fX10 bcg0 0010 00XX`|
|C.SWSP|`110a bcde fghi jk10`|—|`0000 efag hijk 0001 0010 bcd0 0010 0011`|`0000 efag hijk 0001 0X10 bcd0 0010 00XX`|
|C.XOR|`1000 11de f01i jk01`|—|`0000 0000 1ijk 01de f100 01de f011 0011`|`XXXX XX00 1ijk 01de f100 01de f011 X0XX`|

## 面积优先的全 X 区域 · 20,692 个半字

本表把断点、HINT、保留、未启用扩展、全零非法码和自定义空间都视为输出全 X。C.NOP 单独保留，必须顺序执行且无写入副作用。X 只适用于展开字，不改变指令长度判定。使用这一假设时，程序不能依赖全 X 区域的执行行为。

这是后续优化的输入约定。[已有布线结果](results.md)使用较早的 2,771 个全 X 编码，不能当成本表的实测结果。原始映射可查[逐码表](encodings.csv)。

|类别|编码|数量|W[15:0]|附加条件|Y[31:0]|
|---|---|---:|---|---|---|
|断点|C.EBREAK|1|`1001 0000 0000 0010`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.ADD|31|`1001 0000 0XXX XX10`|B≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.ADDI imm=0|31|`0000 XXXX X000 0001`|A≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.ADDI rd=0|63|`000X 0000 0XXX XX01`|N≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.LI|64|`010X 0000 0XXX XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.LUI|63|`011X 0000 0XXX XX01`|N≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.MV|31|`1000 0000 0XXX XX10`|B≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.SLLI imm=0|31|`0000 XXXX X000 0010`|A≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.SLLI rd=0|31|`0000 0000 0XXX XX10`|B≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.SLLI rd=0 shamt=0|1|`0000 0000 0000 0010`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.SRAI|8|`1000 01XX X000 0001`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|HINT|C.SRLI|8|`1000 00XX X000 0001`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|ADDW|64|`1001 11XX X01X XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|C.ADDI16SP|1|`0110 0001 0000 0001`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|C.ADDI4SPN|7|`0000 0000 000X XX00`|W[4:2]≠0|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|C.JR|1|`1000 0000 0000 0010`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|C.LUI|31|`0110 XXXX X000 0001`|A≠2|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|C.LWSP|64|`010X 0000 0XXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|Q0/100|2048|`100X XXXX XXXX XX00`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|SUBW|64|`1001 11XX X00X XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|算术10|64|`1001 11XX X10X XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|保留|算术11|64|`1001 11XX X11X XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|非法|C.ZERO|1|`0000 0000 0000 0000`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|自定义|C.SLLI|1024|`0001 XXXX XXXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|自定义|C.SRAI|256|`1001 01XX XXXX XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|自定义|C.SRLI|256|`1001 00XX XXXX XX01`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FLD|2048|`001X XXXX XXXX XX00`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FLDSP|2048|`001X XXXX XXXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FLW|2048|`011X XXXX XXXX XX00`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FLWSP|2048|`011X XXXX XXXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FSD|2048|`101X XXXX XXXX XX00`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FSDSP|2048|`101X XXXX XXXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FSW|2048|`111X XXXX XXXX XX00`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|
|扩展未启用|C.FSWSP|2048|`111X XXXX XXXX XX10`|—|`XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX`|

[无空格位串 CSV](patterns.csv) · [原始逐位来源](outputs.csv) · [返回目录](README.md)
