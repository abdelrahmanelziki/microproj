; store then load to the same address: the load must wait for the store
ADDI R1, R0, #16
ADD.D F2, F4, F6
S.D F2, 0(R1)
L.D F8, 0(R1)
S.D F8, 8(R1)
