; CSEN 702 Quiz 3 V1. Settings: hit latency 2, miss penalty 4 (first load = 6 cycles),
; MUL/DIV 6, ADD/SUB 3, 2 load, 2 store, 2 add/sub, 2 mul/div stations, R5 = 0
L.D F3, 0(R5)
MUL.D F5, F3, F4
ADD.D F5, F5, F6
SUB.D F5, F6, F4
S.D F5, 8(R5)
