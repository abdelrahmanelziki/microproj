; A burst of independent work to exercise reservation-station capacity.
L.D F0, 0(R1)
L.D F2, 8(R1)
L.D F4, 16(R1)
ADD.D F6, F0, F2
ADD.D F8, F2, F4
ADD.D F10, F0, F4
MUL.D F12, F6, F8
MUL.D F14, F8, F10
DIV.D F16, F12, F14
