; Lecture 11/12 (Tomasulo) Example 1. Settings: LD 2 cycles (hit 2, no misses), ADD/SUB 2,
; MUL 10, DIV 40, 3 load buffers, 3 add/sub stations, 2 mul/div stations. R2 = 0, R3 = 8.
L.D F6, 32(R2)
L.D F2, 44(R3)
MUL.D F0, F2, F4
SUB.D F8, F6, F2
DIV.D F10, F0, F6
ADD.D F6, F8, F2
