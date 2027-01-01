Context: the handoff's --double-ended flag collides with build_double_ended_zmatrix; scan_dihedral's mode='double' means side A moves -delta/2 and side B +delta/2. The draft's -180..180 step 15 example repeated 180 degrees as two frames, and output size was unbounded (RT-07, RT-08).

Decision (mission R7, R8): --mode double|single, default double, documented by effect; a last target equal to the first modulo 360 is dropped, any other repeat refused; more than 1,000 targets is INVALID_SCAN_DEFINITION; SDK target faults pass through with their own codes.

Trade-off: the flag name departs from the handoff's literal text, recorded as a deviation (flag names stay open until the v0.9.x audits).
