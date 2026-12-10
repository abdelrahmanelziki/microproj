; Practice assignment 7 (CSEN 702), integer MUL/ADD written as MUL.D/ADD.D
; Run with: FP mul latency 6, FP add latency 4, 3 add stations, 2 mul stations
MUL.D F3, F1, F2
ADD.D F5, F3, F4
ADD.D F7, F2, F6
ADD.D F10, F8, F9
MUL.D F11, F7, F10
ADD.D F5, F5, F11
