; A two-level loop with a branch inside another branch-controlled loop.
; Optional extra stress case; the official evaluation requires only one branch instruction.
ADDI R1, R0, #0
ADDI R2, R0, #2
ADDI R3, R0, #3
OUTER:
ADDI R1, R1, #1
ADDI R4, R0, #0
INNER:
ADDI R4, R4, #1
BNE R4, R3, INNER
BNE R1, R2, OUTER
