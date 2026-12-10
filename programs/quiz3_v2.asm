; CSEN 702 Quiz 3 V2 (as solved in the answer). DADDUI written as ADDI.
; Settings: hit latency 2, miss penalty 6 (first load = 8 cycles), MUL/DIV 6, ADD/SUB 3,
; 2 stations of each type, R5 = 16. S.D 8(R5) after R5-8 hits the SAME address as the L.D.
L.D F3, 0(R5)
ADDI R5, R5, #-8
MUL.D F5, F3, F4
ADD.D F5, F5, F6
SUB.D F5, F6, F4
S.D F5, 8(R5)
DIV.D F11, F11, F12
