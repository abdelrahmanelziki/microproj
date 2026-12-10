; Lecture 13 (Tomasulo part 5) loop example: multiply an array by the scalar in F2.
; Settings: MUL 4, first load misses (8 cycles), later loads 1 cycle, R1 = 80.
LOOP: L.D F0, 0(R1)
MUL.D F4, F0, F2
S.D F4, 0(R1)
SUBI R1, R1, #8
BNE R1, R0, LOOP
