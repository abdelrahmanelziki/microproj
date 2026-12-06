; Loads touch separate cache blocks when block size is 16 bytes.
ADDI R1, R0, #0
L.D F0, 0(R1)
L.D F2, 16(R1)
L.D F4, 32(R1)
ADD.D F6, F0, F2
ADD.D F8, F6, F4
