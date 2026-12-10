; Uses every instruction the simulator supports (project PDF list), with RAW, WAR and WAW
; hazards, a BEQ that is taken and a BNE loop. Preload: F4 = 2.0, F6 = 1.5, memory 0 = 1.5,
; 8 = 2.5 (the GUI defaults). Run it in both modes; the final registers must be the same.
ADDI R1, R0, #0
ADDI R2, R0, #2
ADDI R5, R0, #100
SW R5, 64(R0)
LW R6, 64(R0)
SD R6, 72(R0)
LD R7, 72(R0)
LOOP: L.D F0, 0(R1)
MUL.D F2, F0, F4
DIV.D F8, F2, F6
SUB.D F10, F8, F0
ADD.D F2, F10, F6
S.D F2, 16(R1)
ADDI R1, R1, #8
SUBI R2, R2, #1
BNE R2, R0, LOOP
S.S F4, 40(R0)
L.S F12, 40(R0)
ADD.S F14, F12, F12
SUB.S F16, F14, F12
MUL.S F18, F16, F14
DIV.S F20, F18, F12
BEQ R2, R0, SKIP
ADDI R9, R0, #99
SKIP: ADDI R10, R7, #1
