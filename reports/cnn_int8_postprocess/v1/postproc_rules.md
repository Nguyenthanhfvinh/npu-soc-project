# RTL rule check

Files: m_cnn_postproc.sv

| Level | Rule | File:line | Finding |
|---|---|---|---|
| ERROR | FIL-06 | m_cnn_postproc.sv:11 | the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06) |
| ERROR | PAR-01 | m_cnn_postproc.sv:22 | localparam 'LPARA_MULT' must be in the parameter port list, directly after the parameters |
| WARN | CMT-01 | m_cnn_postproc.sv:26 | no functional comment before this process |
| WARN | CMT-01 | m_cnn_postproc.sv:42 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:52 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:64 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:68 | no functional comment before this process |
| WARN | CMT-01 | m_cnn_postproc.sv:74 | no functional comment before this assign group |
| WARN | PAR-03 | m_cnn_postproc.sv:57 | literal 32'd1863 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:58 | literal 32'd51 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:59 | literal 2'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:60 | literal 2'd3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:75 | literal 8'd127 may be a magic number (P10); name it with a parameter, localparam or enum member |

Rules failed: FIL-06, PAR-01
Rules warned: CMT-01, PAR-03
Rules clean: ARI-04, CMT-05, COM-02, COM-03, COM-04, COM-06, COM-07, ENM-01, ENM-03, ENM-04, ENM-05, ENM-06, FIL-01, FIL-02, FIL-03, FIL-04, FIL-05, HIE-01, HIE-02, HIE-03, HIE-05, NAM-07, NAM-08, NAM-09, NAM-TBL, P1, P11, P12, P13, P14, P17, P18, P19, P2, P20, P21, P22, P24, P25, P26, P27, P29, P3, P30, P4, P6, P7, PAR-02, R-019, R-027, R-032, R-035, R-036, R-038, R-071, R-072, SCP-01, SEC-8.1, SEQ-01, TYP-02, TYP-06
