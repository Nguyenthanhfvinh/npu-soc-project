# RTL rule check

Files: m_cnn_postproc.sv, m_csr_sync_fifo.sv, m_zed_ctrl_csr.sv, npu_array.sv, npu_axi_dma.sv, npu_axi_isolation.sv, npu_collector.sv, npu_compute.sv, npu_controller.sv, npu_csr.sv, npu_isolation_guard.sv, npu_pe.sv, npu_platform_wrapper.sv, npu_scratchpad.sv, npu_skew.sv, npu_sram_macro.sv, npu_top.sv, zedboard_axil_bridge.sv, zedboard_npu_subsys.sv, zedboard_npu_subsys_v.v

| Level | Rule | File:line | Finding |
|---|---|---|---|
| ERROR | ARI-04 | npu_csr.sv:123 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_csr.sv:153 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_csr.sv:188 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_csr.sv:211 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_csr.sv:222 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_csr.sv:226 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | ARI-04 | npu_sram_macro.sv:9 | for loop index must be an int (or genvar) declared in the for header |
| ERROR | CMT-05 | npu_axi_isolation.sv:6 | line with a comment is 102 characters; the limit is 100 |
| ERROR | CMT-05 | npu_compute.sv:2 | line with a comment is 109 characters; the limit is 100 |
| ERROR | CMT-05 | npu_csr.sv:7 | line with a comment is 103 characters; the limit is 100 |
| ERROR | CMT-05 | npu_platform_wrapper.sv:2 | line with a comment is 101 characters; the limit is 100 |
| ERROR | CMT-05 | zedboard_axil_bridge.sv:2 | line with a comment is 104 characters; the limit is 100 |
| ERROR | CMT-05 | zedboard_npu_subsys.sv:6 | line with a comment is 107 characters; the limit is 100 |
| ERROR | COM-07 | npu_csr.sv:90 | 'status_word' is assigned only inside if / case of an always_comb: assign a default at the top of the process or a latch is inferred (COM-07, COM-02, P7) |
| ERROR | COM-07 | npu_csr.sv:120 | 'i' is assigned only inside if / case of an always_comb: assign a default at the top of the process or a latch is inferred (COM-07, COM-02, P7) |
| ERROR | COM-07 | npu_csr.sv:150 | 'cfg_d' is assigned only inside if / case of an always_comb: assign a default at the top of the process or a latch is inferred (COM-07, COM-02, P7) |
| ERROR | COM-07 | npu_csr.sv:150 | 'i' is assigned only inside if / case of an always_comb: assign a default at the top of the process or a latch is inferred (COM-07, COM-02, P7) |
| ERROR | FIL-01 | m_csr_sync_fifo.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | m_csr_sync_fifo.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | m_csr_sync_fifo.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | m_csr_sync_fifo.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | m_csr_sync_fifo.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_array.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_axi_dma.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_axi_isolation.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_collector.sv:1 | the file must start with the header comment (Project, Author, AI Flow, AI Flow Page, Date, Description) |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_compute.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_controller.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_csr.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_isolation_guard.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_pe.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_platform_wrapper.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_scratchpad.sv:1 | the file must start with the header comment (Project, Author, AI Flow, AI Flow Page, Date, Description) |
| ERROR | FIL-01 | npu_skew.sv:1 | the file must start with the header comment (Project, Author, AI Flow, AI Flow Page, Date, Description) |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_sram_macro.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | npu_top.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | zedboard_axil_bridge.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys.sv:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'Project:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'Author:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'AI Flow:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'AI Flow Page:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'Date:' is missing or empty |
| ERROR | FIL-01 | zedboard_npu_subsys_v.v:1 | header field 'Description:' is missing or empty |
| ERROR | FIL-04 | npu_axi_dma.sv:58 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:59 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:127 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:130 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:142 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:144 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:154 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:165 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:170 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:185 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:198 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:200 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:230 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_dma.sv:231 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:61 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:70 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:71 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:72 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:73 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:76 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:80 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:84 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:89 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_axi_isolation.sv:99 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_collector.sv:27 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_collector.sv:34 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_compute.sv:44 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_compute.sv:55 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:101 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:117 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:118 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:127 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:130 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_controller.sv:182 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:100 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:101 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:110 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:116 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:124 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:125 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:126 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:128 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:129 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:130 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:131 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:132 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:133 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:134 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:135 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:137 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:173 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:177 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:204 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:205 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:231 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:232 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:233 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:235 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_csr.sv:236 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:25 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:39 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:39 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:44 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:44 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:47 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:53 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_isolation_guard.sv:54 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_pe.sv:25 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_pe.sv:26 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_platform_wrapper.sv:36 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_platform_wrapper.sv:36 | statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_platform_wrapper.sv:90 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_scratchpad.sv:13 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_sram_macro.sv:9 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_sram_macro.sv:9 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_sram_macro.sv:10 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_top.sv:125 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_top.sv:126 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_top.sv:129 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_top.sv:129 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | npu_top.sv:132 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | zedboard_npu_subsys.sv:255 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | zedboard_npu_subsys.sv:256 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | zedboard_npu_subsys.sv:257 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-04 | zedboard_npu_subsys.sv:285 | statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04) |
| ERROR | FIL-05 | m_csr_sync_fifo.sv:18 | port 'i_w_data' is not aligned: keyword, type, width and name start in the same columns for every port, each column as narrow as its longest entry (FIL-05) |
| ERROR | FIL-05 | npu_array.sv:3 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_axi_isolation.sv:10 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_collector.sv:2 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_compute.sv:7 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_pe.sv:5 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_platform_wrapper.sv:12 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | npu_skew.sv:2 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-05 | zedboard_axil_bridge.sv:6 | port 'clk_i' is not aligned: keyword, type, width and name start in the same columns for every port, each column as narrow as its longest entry (FIL-05) |
| ERROR | FIL-05 | zedboard_npu_subsys.sv:14 | port 'aclk' is not aligned: keyword, type, width and name start in the same columns for every port, each column as narrow as its longest entry (FIL-05) |
| ERROR | FIL-05 | zedboard_npu_subsys_v.v:8 | port line not in the form 'direction type [width] name' (FIL-05) |
| ERROR | FIL-06 | m_cnn_postproc.sv:11 | the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06) |
| ERROR | FIL-06 | m_csr_sync_fifo.sv:14 | the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06) |
| ERROR | FIL-06 | zedboard_axil_bridge.sv:6 | the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06) |
| ERROR | FIL-06 | zedboard_axil_bridge.sv:8 | separate the port groups with one blank line (FIL-06) |
| ERROR | FIL-06 | zedboard_npu_subsys.sv:14 | the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06) |
| ERROR | NAM-09 | zedboard_npu_subsys.sv:125 | instance 'u_axil_bridge' of cell 'zedboard_axil_bridge' must be named u_dont_touch_<function> |
| ERROR | NAM-09 | zedboard_npu_subsys.sv:155 | instance 'u_npu_wrapper' of cell 'npu_platform_wrapper' must be named u_dont_touch_<function> |
| ERROR | NAM-09 | zedboard_npu_subsys_v.v:140 | instance 'u_impl' of cell 'zedboard_npu_subsys' must be named u_dont_touch_<function> |
| ERROR | NAM-TBL | m_csr_sync_fifo.sv:14 | clock input 'i_clk' must be named i_clk_<domain> |
| ERROR | NAM-TBL | m_csr_sync_fifo.sv:15 | reset input 'i_rst_n' must be named i_rst_n_<domain> |
| ERROR | NAM-TBL | m_zed_ctrl_csr.sv:290 | assigned signal 'reg_addr' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | m_zed_ctrl_csr.sv:291 | assigned signal 'reg_wdata' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | m_zed_ctrl_csr.sv:292 | assigned signal 'reg_wstrb' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | m_zed_ctrl_csr.sv:303 | assigned signal 'reg_axi_rr_read_nxt' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:3 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:3 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:4 | input port 'ce_row_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:4 | input port 'flush_row_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:4 | input port 'clear_acc_row_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:5 | input port 'a_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:5 | input port 'b_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:5 | input port 'av_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:5 | input port 'bv_i' must start with i_ |
| ERROR | NAM-TBL | npu_array.sv:6 | output port 'accumulators_o' must start with o_ |
| ERROR | NAM-TBL | npu_array.sv:9 | generate block 'rows' must be named gen_<function> |
| ERROR | NAM-TBL | npu_array.sv:10 | generate block 'cols' must be named gen_<function> |
| ERROR | NAM-TBL | npu_array.sv:12 | assigned signal 'ax' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:12 | assigned signal 'avx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:13 | assigned signal 'ax' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:13 | assigned signal 'avx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:14 | assigned signal 'bx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:14 | assigned signal 'bvx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:15 | assigned signal 'bx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_array.sv:15 | assigned signal 'bvx' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:10 | parameter 'RD_MAX_OUT' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_axi_dma.sv:11 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:11 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:11 | input port 'abort_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:11 | input port 'isolation_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:11 | input port 'recover_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:12 | input port 'pipe_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:13 | input port 'cmd_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:13 | input port 'cmd_write_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:13 | input port 'cmd_addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:13 | input port 'cmd_bytes_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:14 | output port 'cmd_ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:14 | output port 'done_valid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:14 | output port 'done_ok_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:14 | output port 'done_quiesced_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:14 | input port 'done_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:15 | output port 'buffer_we_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:15 | output port 'buffer_word_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:15 | output port 'buffer_data_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:16 | output port 'c_re_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:16 | output port 'c_addr_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:16 | input port 'c_data_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:16 | input port 'c_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:17 | output port 'araddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:17 | output port 'awaddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:17 | output port 'arlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:17 | output port 'awlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'arsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'awsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'arburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'awburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'arid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:18 | output port 'awid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'arvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'awvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'wvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'wlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'rready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:19 | output port 'bready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'arready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'awready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'wready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'rvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'bvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:20 | input port 'rlast_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:21 | input port 'rdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:21 | input port 'rresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:21 | input port 'bresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:21 | input port 'rid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:21 | input port 'bid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:22 | output port 'wdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:22 | output port 'wstrb_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:23 | output port 'protocol_fault_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:23 | output port 'mon_ar_owned_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:23 | output port 'mon_aw_owned_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:23 | output port 'mon_wlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:23 | output port 'mon_final_b_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:24 | output port 'burst_complete_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_dma.sv:26 | localparam 'IDLE' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_axi_dma.sv:73 | assigned signal 'cmd_ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:74 | assigned signal 'araddr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:74 | assigned signal 'awaddr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:75 | assigned signal 'arlen_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:75 | assigned signal 'awlen_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'arsize_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'awsize_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'arburst_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'awburst_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'arid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:76 | assigned signal 'awid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:77 | assigned signal 'arvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:78 | assigned signal 'awvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:79 | assigned signal 'wvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:81 | assigned signal 'wdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:82 | assigned signal 'wlast_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:83 | assigned signal 'wstrb_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:84 | assigned signal 'rready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:85 | assigned signal 'bready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:92 | assigned signal 'c_re_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:93 | assigned signal 'c_addr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:95 | assigned signal 'buffer_we_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:98 | assigned signal 'buffer_word_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:99 | assigned signal 'buffer_data_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:100 | assigned signal 'mon_ar_owned_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:101 | assigned signal 'mon_aw_owned_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:101 | assigned signal 'mon_wlast_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:102 | assigned signal 'mon_final_b_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:110 | assigned signal 'burst_complete_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_dma.sv:117 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'beats_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'w_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'word_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:118 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'wlast_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'wdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'error_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:119 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:120 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:120 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:120 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:120 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:121 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:121 | sequential state 'pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:121 | sequential state 'ar_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:122 | sequential state 'oc_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:122 | sequential state 'lf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:122 | sequential state 'lf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:122 | sequential state 'rw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:122 | sequential state 'stop_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:123 | sequential state 'lenf_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:123 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'wf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'c_inflight_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'c_inflight_last_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'w_iss_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:124 | sequential state 'wf_data_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:125 | sequential state 'wf_data_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:125 | sequential state 'wf_last_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:125 | sequential state 'wf_last_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:127 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:128 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:130 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:132 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:133 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:133 | sequential state 'beats_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:133 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'w_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'word_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:134 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:135 | sequential state 'error_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:135 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:135 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:135 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:135 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:136 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:136 | sequential state 'pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:136 | sequential state 'ar_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'oc_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'lf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'lf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'rw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'stop_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:137 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:138 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:138 | sequential state 'wf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:138 | sequential state 'c_inflight_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:138 | sequential state 'w_iss_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:140 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:141 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:141 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:142 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:143 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:143 | sequential state 'ar_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:144 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:148 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:148 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:149 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:150 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:150 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:150 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:150 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:150 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:154 | sequential state 'error_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:155 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:156 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:156 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:156 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:156 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:158 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:158 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:159 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:159 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:159 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:160 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:161 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:161 | sequential state 'word_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:162 | sequential state 'beats_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:163 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:165 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:170 | sequential state 'stop_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:171 | sequential state 'lenf_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:172 | sequential state 'lf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:172 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:173 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:173 | sequential state 'beats_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:175 | sequential state 'oc_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:177 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:178 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:178 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:178 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:178 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:178 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:182 | sequential state 'error_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:182 | sequential state 'stop_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:182 | sequential state 'rw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:184 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:184 | sequential state 'lf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:185 | sequential state 'r_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:187 | sequential state 'ar_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:189 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:190 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:190 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:190 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:198 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:200 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:201 | sequential state 'wdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:202 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:202 | sequential state 'wlast_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:202 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:204 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:204 | sequential state 'w_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:205 | sequential state 'c_inflight_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:207 | sequential state 'w_iss_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:207 | sequential state 'c_inflight_last_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:208 | sequential state 'wf_data_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:209 | sequential state 'wf_last_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:209 | sequential state 'wf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:211 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:211 | sequential state 'w_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:211 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:214 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:215 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:215 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:215 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:215 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:215 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:218 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:218 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:218 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:218 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:218 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:219 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:219 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:220 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:220 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:220 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:221 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:222 | sequential state 'left_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:222 | sequential state 'word_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:223 | sequential state 'beats_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:223 | sequential state 'w_count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:224 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:224 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:224 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:224 | sequential state 'w_iss_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:225 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:225 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:225 | sequential state 'wf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:225 | sequential state 'c_inflight_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:230 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:231 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:232 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:234 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:234 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:238 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:239 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:239 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:239 | sequential state 'done_ok_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:239 | sequential state 'done_quiesced_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:239 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:240 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:242 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'done_valid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'protocol_fault_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'wvalid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'read_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:243 | sequential state 'held_ar_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:244 | sequential state 'held_aw_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:244 | sequential state 'ar_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:245 | sequential state 'oc_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:245 | sequential state 'lf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:245 | sequential state 'lf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:245 | sequential state 'stop_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:245 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:246 | sequential state 'wf_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:246 | sequential state 'wf_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:246 | sequential state 'c_inflight_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:246 | sequential state 'w_iss_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:264 | sequential state 'oc_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_dma.sv:272 | sequential state 'wf_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'isolate_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'isolation_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'recover_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'commit_idle_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:10 | input port 'receiver_reset_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:11 | input port 'pipe_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:12 | input port 'u_araddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:12 | input port 'u_awaddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:12 | input port 'u_arlen_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:12 | input port 'u_awlen_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_arvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_awvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_wvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_wlast_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_rready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'u_bready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:13 | input port 'rvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:14 | input port 'u_wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:14 | input port 'u_wstrb_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_arready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_awready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_wready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_rvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_bvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'u_rlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:15 | output port 'rready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:16 | output port 'u_rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:16 | output port 'u_rresp_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:16 | output port 'u_bresp_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:16 | output port 'u_rid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:16 | output port 'u_bid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:17 | output port 'araddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:17 | output port 'awaddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:17 | output port 'arlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:17 | output port 'awlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:18 | output port 'arvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:18 | output port 'awvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:18 | output port 'wvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:18 | output port 'wlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:18 | output port 'bready_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:19 | output port 'wdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:19 | output port 'wstrb_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:20 | input port 'arready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:20 | input port 'awready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:20 | input port 'wready_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:20 | input port 'bvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:20 | input port 'rlast_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:21 | input port 'rdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:21 | input port 'rresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:21 | input port 'bresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:21 | input port 'rid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:21 | input port 'bid_i' must start with i_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:22 | output port 'clean_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:22 | output port 'dropped_r_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:22 | output port 'dropped_b_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:23 | output port 'read_pending_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:23 | output port 'write_pending_o' must start with o_ |
| ERROR | NAM-TBL | npu_axi_isolation.sv:40 | assigned signal 'u_arready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:41 | assigned signal 'u_awready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:42 | assigned signal 'u_wready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:44 | assigned signal 'arvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:44 | assigned signal 'araddr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:44 | assigned signal 'arlen_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:45 | assigned signal 'awvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:45 | assigned signal 'awaddr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:45 | assigned signal 'awlen_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:46 | assigned signal 'wvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:47 | assigned signal 'wdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:47 | assigned signal 'wstrb_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:47 | assigned signal 'wlast_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:49 | assigned signal 'rready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:50 | assigned signal 'bready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:51 | assigned signal 'u_rvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:51 | assigned signal 'u_rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:51 | assigned signal 'u_rresp_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:51 | assigned signal 'u_rid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:51 | assigned signal 'u_rlast_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:52 | assigned signal 'u_bvalid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:53 | assigned signal 'u_bresp_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:53 | assigned signal 'u_bid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:54 | assigned signal 'clean_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:55 | assigned signal 'read_pending_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:55 | assigned signal 'write_pending_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_axi_isolation.sv:65 | sequential state 'ar_offer' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rd_out' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rl_wr' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rl_rd' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rlen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'ra' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rn' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'aw_have' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'forwarding' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'aw_sent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'wa' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'wn' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:66 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'wd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'wb_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:67 | sequential state 'rv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'rd' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'rr' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'ri' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'rl' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'bv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'br' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'bi' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'dropped_r_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:68 | sequential state 'dropped_b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:70 | sequential state 'rv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:71 | sequential state 'bv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:72 | sequential state 'ar_offer' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:72 | sequential state 'ra' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:72 | sequential state 'rn' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:72 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:73 | sequential state 'ar_offer' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:73 | sequential state 'rlen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:73 | sequential state 'rl_wr' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:73 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:73 | sequential state 'rd_out' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:76 | sequential state 'dropped_r_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:77 | sequential state 'rv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:77 | sequential state 'rd' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:77 | sequential state 'rr' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:77 | sequential state 'ri' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:77 | sequential state 'rl' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:79 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:79 | sequential state 'rl_rd' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:80 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:83 | sequential state 'aw_have' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:83 | sequential state 'wa' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:83 | sequential state 'wn' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:84 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:85 | sequential state 'forwarding' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:86 | sequential state 'aw_sent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:86 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:86 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:87 | sequential state 'wd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:87 | sequential state 'wb_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:87 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:87 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:89 | sequential state 'aw_sent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:90 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:92 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:93 | sequential state 'wd_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:93 | sequential state 'wb_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:93 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:93 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:94 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:95 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:99 | sequential state 'dropped_b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:100 | sequential state 'bv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:100 | sequential state 'br' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:100 | sequential state 'bi' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'forwarding' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'aw_have' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'aw_sent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:101 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'rv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'bv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'aw_have' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:103 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:104 | sequential state 'rv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'bv' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'aw_have' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'ws' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'wsent' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'wv_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'wl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:105 | sequential state 'rseen' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:113 | sequential state 'wc' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:122 | sequential state 'rd_out' must be named reg_<name> |
| ERROR | NAM-TBL | npu_axi_isolation.sv:123 | sequential state 'rd_out' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'sync_clear_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'start_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'cnn_int8_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'rows_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:2 | input port 'accumulators_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:3 | output port 'ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:3 | output port 'done_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:3 | input port 'done_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_collector.sv:4 | output port 'we_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:4 | output port 'addr_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:4 | output port 'data_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:5 | output port 'words_o' must start with o_ |
| ERROR | NAM-TBL | npu_collector.sv:14 | assigned signal 'ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_collector.sv:15 | assigned signal 'we_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_collector.sv:16 | assigned signal 'addr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_collector.sv:17 | assigned signal 'data_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_collector.sv:27 | sequential state 'partial_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:30 | sequential state 'draining_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:30 | sequential state 'active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:30 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:30 | sequential state 'words_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:31 | sequential state 'draining_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:31 | sequential state 'active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:31 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:31 | sequential state 'words_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:33 | sequential state 'draining_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:33 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:34 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:35 | sequential state 'active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:35 | sequential state 'words_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:36 | sequential state 'words_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:38 | sequential state 'active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:38 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_collector.sv:38 | sequential state 'draining_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'sync_clear_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'ce_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'start_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:7 | input port 'clear_acc_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:8 | input port 'rows_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:8 | input port 'cols_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:8 | input port 'k_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:9 | input port 'a_data_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:9 | input port 'b_data_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:9 | input port 'a_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:9 | input port 'b_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:10 | output port 'ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:10 | output port 'done_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:10 | input port 'done_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_compute.sv:11 | output port 'ram_re_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:11 | output port 'ram_addr_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:11 | output port 'ram_ce_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:12 | output port 'accumulators_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:12 | output port 'active_o' must start with o_ |
| ERROR | NAM-TBL | npu_compute.sv:22 | assigned signal 'ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_compute.sv:23 | assigned signal 'ram_re_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_compute.sv:24 | assigned signal 'ram_addr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_compute.sv:25 | assigned signal 'ram_ce_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_compute.sv:33 | sequential state 'active_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'issued_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'ticks_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:34 | sequential state 'a_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:35 | sequential state 'b_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:35 | sequential state 'av_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:35 | sequential state 'bv_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:35 | sequential state 'row_active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:36 | sequential state 'row_flush_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:36 | sequential state 'row_clear_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:36 | sequential state 'skew_a_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:37 | sequential state 'skew_b_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:37 | sequential state 'skew_a_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:37 | sequential state 'skew_b_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:38 | sequential state 'active_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'issued_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'ticks_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:39 | sequential state 'a_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:40 | sequential state 'b_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:40 | sequential state 'av_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:40 | sequential state 'bv_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:40 | sequential state 'row_active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:41 | sequential state 'row_flush_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:41 | sequential state 'row_clear_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:41 | sequential state 'skew_a_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:42 | sequential state 'skew_b_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:42 | sequential state 'skew_a_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:42 | sequential state 'skew_b_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:44 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:45 | sequential state 'active_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'issued_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'ticks_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:46 | sequential state 'a_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:47 | sequential state 'b_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:47 | sequential state 'av_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:47 | sequential state 'bv_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:47 | sequential state 'row_active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:48 | sequential state 'row_flush_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:48 | sequential state 'row_clear_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:48 | sequential state 'skew_a_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:49 | sequential state 'skew_b_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:49 | sequential state 'skew_a_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:49 | sequential state 'skew_b_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:50 | sequential state 'row_flush_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:51 | sequential state 'row_clear_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:51 | sequential state 'skew_a_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:51 | sequential state 'skew_b_fl_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:51 | sequential state 'a_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:52 | sequential state 'b_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:52 | sequential state 'av_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:53 | sequential state 'bv_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:55 | sequential state 'issued_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:55 | sequential state 'ticks_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:57 | sequential state 'active_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:58 | sequential state 'row_active_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:58 | sequential state 'skew_a_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:58 | sequential state 'skew_b_act_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:58 | sequential state 'av_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:59 | sequential state 'bv_pipe_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_compute.sv:59 | sequential state 'done_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:9 | parameter 'ENABLE_PINGPONG' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'start_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'soft_reset_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'stage_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'isolation_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'recover_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'external_fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:10 | input port 'k_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:11 | input port 'a_broadcast_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:11 | input port 'cnn_int8_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:11 | input port 'n_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:12 | input port 'trim_k_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:13 | input port 'm_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:13 | input port 'a_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:13 | input port 'b_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:13 | input port 'c_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:14 | input port 'dma_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:14 | input port 'compute_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:14 | input port 'collect_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:15 | input port 'dma_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:15 | input port 'dma_ok_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:15 | input port 'dma_quiesced_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:15 | input port 'compute_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:15 | input port 'collect_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_controller.sv:16 | output port 'dma_cmd_valid_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:16 | output port 'dma_write_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:16 | output port 'compute_start_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:16 | output port 'collect_start_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'done_ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'abort_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'stage_valid_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'stage_accept_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'owner_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:17 | output port 'hold_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'stage_advance_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'job_done_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'job_error_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'fault_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'reset_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:18 | output port 'recovery_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:19 | output port 'error_code_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:19 | output port 'index_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:19 | output port 'tile_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:19 | output port 'chunk_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:20 | output port 'kind_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:20 | output port 'address_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:20 | output port 'bytes_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:21 | output port 'rows_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:21 | output port 'cols_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:21 | output port 'valid_k_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:22 | output port 'clear_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:22 | output port 'last_k_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:22 | output port 'last_tile_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:23 | output port 'wr_bank_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:23 | output port 'rd_bank_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:23 | output port 'bg_busy_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:23 | output port 'bg_advance_o' must start with o_ |
| ERROR | NAM-TBL | npu_controller.sv:25 | localparam 'IDLE' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_controller.sv:48 | assigned signal 'address_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:50 | assigned signal 'bytes_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:51 | assigned signal 'rows_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:52 | assigned signal 'cols_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:53 | assigned signal 'valid_k_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:54 | assigned signal 'clear_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:55 | assigned signal 'last_k_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:56 | assigned signal 'last_tile_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:58 | assigned signal 'wr_bank_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:59 | assigned signal 'rd_bank_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:60 | assigned signal 'bg_busy_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:61 | assigned signal 'can_overlap' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:62 | assigned signal 'engine_ready' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:64 | assigned signal 'stage_valid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:65 | assigned signal 'stage_accept_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:66 | assigned signal 'dma_cmd_valid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:67 | assigned signal 'dma_write_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:68 | assigned signal 'compute_start_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:69 | assigned signal 'collect_start_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:70 | assigned signal 'owner_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:71 | assigned signal 'hold_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:72 | assigned signal 'bg_launch' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:73 | assigned signal 'completion' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:75 | assigned signal 'ok' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:76 | assigned signal 'quiesced' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:77 | assigned signal 'done_ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:78 | assigned signal 'abort_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:79 | assigned signal 'fault_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:80 | assigned signal 'fg_advance' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:81 | assigned signal 'bg_event' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:83 | assigned signal 'bg_advance_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:84 | assigned signal 'stage_advance_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:85 | assigned signal 'job_done_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:86 | assigned signal 'retire_now' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:87 | assigned signal 'drain_retire' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:88 | assigned signal 'reset_ack_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:89 | assigned signal 'job_error_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:90 | assigned signal 'recovery_ack_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:91 | assigned signal 'error_code_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_controller.sv:94 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'drain_abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'rd_bank_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'bg_busy_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'bg_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:95 | sequential state 'index_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'tile_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'm_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'n_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:96 | sequential state 'mt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'nt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'q_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'm_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'n_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'n_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'k_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:97 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'first_cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'first_vk_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'last_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:98 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:99 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:99 | sequential state 'c_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:99 | sequential state 'a_row_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:101 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:101 | sequential state 'bg_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:104 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'drain_abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'rd_bank_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'bg_busy_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'bg_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:105 | sequential state 'index_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'tile_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'm_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'n_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:106 | sequential state 'mt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:107 | sequential state 'nt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:107 | sequential state 'q_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:107 | sequential state 'm_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:108 | sequential state 'n_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:108 | sequential state 'n_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:108 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:109 | sequential state 'k_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:109 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:110 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:110 | sequential state 'first_cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:110 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:111 | sequential state 'first_vk_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:111 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:112 | sequential state 'last_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:113 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:114 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:114 | sequential state 'c_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:114 | sequential state 'a_row_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:117 | sequential state 'bg_busy_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:118 | sequential state 'rd_bank_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:121 | sequential state 'bg_busy_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:122 | sequential state 'index_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:122 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:122 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:122 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:122 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:123 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:123 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:124 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:125 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:127 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:130 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:132 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:132 | sequential state 'drain_abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:133 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:133 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:134 | sequential state 'index_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:136 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:136 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:137 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:137 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:139 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:140 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:140 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:141 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:141 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:142 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:143 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:145 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:146 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:147 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:149 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:150 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:150 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:151 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:153 | sequential state 'tile_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:154 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:154 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:154 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:154 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:155 | sequential state 'c_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:156 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:157 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:158 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:160 | sequential state 'n_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:161 | sequential state 'n_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:162 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:163 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:164 | sequential state 'last_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:166 | sequential state 'n_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:167 | sequential state 'm_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:168 | sequential state 'n_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:169 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:170 | sequential state 'm_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:171 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:172 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:173 | sequential state 'a_row_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:174 | sequential state 'last_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:181 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:181 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:181 | sequential state 'drain_abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:182 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:183 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'drain_abort_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'rd_bank_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'bg_busy_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'bg_pending_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:184 | sequential state 'index_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'tile_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'chunk_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'kind_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'm_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'n_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:185 | sequential state 'mt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'nt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'q_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'm_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'n_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'n_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'k_rem_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'k_full_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:186 | sequential state 'rows_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'first_cols_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'valid_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'first_vk_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'last_k_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'last_tile_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:187 | sequential state 'a_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:188 | sequential state 'b_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:188 | sequential state 'c_cur_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_controller.sv:188 | sequential state 'a_row_base_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:8 | parameter 'BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_csr.sv:9 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:9 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:9 | input port 'isolate_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:10 | input port 'valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:10 | input port 'write_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:10 | input port 'addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:10 | input port 'wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:10 | input port 'wstrb_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:11 | output port 'ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:11 | output port 'error_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:11 | output port 'rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:11 | output port 'a_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:12 | input port 'dma_addr_bits_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:12 | input port 'ram_first_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:12 | input port 'ram_last_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:12 | input port 'ram_region_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'start_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'soft_reset_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'idle_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'busy_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'quiesce_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'fault_hold_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:13 | output port 'irq_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'm_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'n_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'k_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'job_id_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'action_count_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:14 | output port 'action_index_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:15 | output port 'b_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:15 | output port 'c_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'stage_advance_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'job_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'job_error_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'reset_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:16 | input port 'recovery_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:17 | input port 'engine_error_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:18 | output port 'monitor_status_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:18 | output port 'monitor_error_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:18 | output port 'monitor_pending_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:18 | output port 'monitor_mask_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:18 | output port 'monitor_reject_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:19 | input port 'a_broadcast_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:20 | input port 'cnn_int8_i' must start with i_ |
| ERROR | NAM-TBL | npu_csr.sv:21 | output port 'cnn_int8_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:21 | output port 'a_broadcast_o' must start with o_ |
| ERROR | NAM-TBL | npu_csr.sv:23 | localparam 'IDLE' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_csr.sv:78 | assigned signal 'ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:79 | assigned signal 'monitor_status_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:79 | assigned signal 'monitor_error_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:79 | assigned signal 'monitor_pending_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:80 | assigned signal 'monitor_mask_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:80 | assigned signal 'monitor_reject_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:81 | assigned signal 'idle_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:82 | assigned signal 'busy_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:83 | assigned signal 'quiesce_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:84 | assigned signal 'fault_hold_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:85 | assigned signal 'irq_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:86 | assigned signal 'job_id_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:86 | assigned signal 'action_count_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:86 | assigned signal 'action_index_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:87 | assigned signal 'fire' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:88 | assigned signal 'soft_reset_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:91 | combinational signal 'status_word' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:120 | combinational signal 'validation_error' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:150 | combinational signal 'phase_d' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_csr.sv:216 | sequential state 'phase_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'irq_en_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'irq_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'err_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'reject_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'jobs_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'index_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:217 | sequential state 'start_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:218 | sequential state 'soft_reset_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:218 | sequential state 'iso_seen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:218 | sequential state 'engine_started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:218 | sequential state 'm_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'n_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'k_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'a_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'c_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'a_broadcast_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'cnn_int8_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:219 | sequential state 'tiles_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'a_tiles_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'chunks_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'apt_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'c_last_off_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'dim_bad_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:220 | sequential state 'dim_bad_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:221 | sequential state 'action_total_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:221 | sequential state 'a_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:221 | sequential state 'b_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:221 | sequential state 'c_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:222 | sequential state 'cfg_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:223 | sequential state 'phase_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:224 | sequential state 'irq_en_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:224 | sequential state 'irq_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:224 | sequential state 'err_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:224 | sequential state 'reject_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:224 | sequential state 'jobs_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:225 | sequential state 'count_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:225 | sequential state 'index_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:226 | sequential state 'cfg_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:226 | sequential state 'soft_reset_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:231 | sequential state 'iso_seen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:232 | sequential state 'iso_seen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:233 | sequential state 'iso_seen_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:235 | sequential state 'engine_started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:236 | sequential state 'engine_started_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:239 | sequential state 'm_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:240 | sequential state 'n_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:240 | sequential state 'k_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:240 | sequential state 'a_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:241 | sequential state 'b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:241 | sequential state 'c_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:241 | sequential state 'a_broadcast_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:242 | sequential state 'cnn_int8_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:243 | sequential state 'tiles_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:244 | sequential state 'a_tiles_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:245 | sequential state 'chunks_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:246 | sequential state 'apt_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:247 | sequential state 'c_last_off_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:248 | sequential state 'dim_bad_v1_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:254 | sequential state 'dim_bad_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:255 | sequential state 'action_total_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:256 | sequential state 'a_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:257 | sequential state 'b_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:258 | sequential state 'c_sum_v2_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_csr.sv:262 | sequential state 'start_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:4 | parameter 'BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:5 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:5 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:5 | input port 'fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:5 | input port 'protocol_fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:5 | input port 'recovery_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:6 | input port 'valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:6 | input port 'write_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:6 | input port 'addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:6 | input port 'wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:6 | input port 'wstrb_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:7 | output port 'error_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:7 | output port 'rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:8 | input port 'ar_fire_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:8 | input port 'rlast_fire_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:8 | input port 'aw_fire_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:8 | input port 'b_fire_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:9 | input port 'fabric_isolated_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:9 | input port 'domain_reset_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:9 | input port 'old_responses_blocked_i' must start with i_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:10 | output port 'isolate_req_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:10 | output port 'isolation_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:10 | output port 'recover_req_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:11 | output port 'epoch_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:11 | output port 'reads_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:11 | output port 'writes_o' must start with o_ |
| ERROR | NAM-TBL | npu_isolation_guard.sv:20 | assigned signal 'error_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_isolation_guard.sv:23 | combinational signal 'rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_isolation_guard.sv:32 | sequential state 'isolate_req_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:33 | sequential state 'isolation_ack_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:33 | sequential state 'recover_req_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:33 | sequential state 'qualified_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:34 | sequential state 'recovered_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:34 | sequential state 'epoch_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:34 | sequential state 'reads_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:34 | sequential state 'writes_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:34 | sequential state 'fault_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:35 | sequential state 'recover_req_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:38 | sequential state 'reads_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:39 | sequential state 'reads_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:39 | sequential state 'fault_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:43 | sequential state 'writes_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:44 | sequential state 'writes_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:44 | sequential state 'fault_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:47 | sequential state 'fault_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:48 | sequential state 'isolate_req_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:49 | sequential state 'epoch_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:49 | sequential state 'recovered_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:49 | sequential state 'qualified_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:49 | sequential state 'isolation_ack_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:51 | sequential state 'qualified_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:53 | sequential state 'isolation_ack_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:54 | sequential state 'qualified_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:55 | sequential state 'recovered_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:55 | sequential state 'reads_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:55 | sequential state 'writes_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:55 | sequential state 'fault_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:56 | sequential state 'isolate_req_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:57 | sequential state 'isolation_ack_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:57 | sequential state 'qualified_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_isolation_guard.sv:57 | sequential state 'recovered_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:5 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:5 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:5 | input port 'ce_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:5 | input port 'flush_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:5 | input port 'clear_acc_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:6 | input port 'signed' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:6 | input port 'b_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:6 | output port 'signed' must start with o_ |
| ERROR | NAM-TBL | npu_pe.sv:6 | output port 'signed' must start with o_ |
| ERROR | NAM-TBL | npu_pe.sv:7 | input port 'av_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:7 | input port 'bv_i' must start with i_ |
| ERROR | NAM-TBL | npu_pe.sv:8 | output port 'b_o' must start with o_ |
| ERROR | NAM-TBL | npu_pe.sv:9 | output port 'av_o' must start with o_ |
| ERROR | NAM-TBL | npu_pe.sv:9 | output port 'bv_o' must start with o_ |
| ERROR | NAM-TBL | npu_pe.sv:15 | sequential state 'a_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'av_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'bv_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'acc_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'prod_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:16 | sequential state 'mul_v_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:18 | sequential state 'av_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:19 | sequential state 'bv_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:19 | sequential state 'a_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:19 | sequential state 'b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:19 | sequential state 'prod_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:19 | sequential state 'mul_v_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:20 | sequential state 'a_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:21 | sequential state 'b_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:21 | sequential state 'av_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:21 | sequential state 'bv_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:21 | sequential state 'prod_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:22 | sequential state 'mul_v_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:25 | sequential state 'acc_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_pe.sv:26 | sequential state 'acc_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:5 | parameter 'SRAM_TECH' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:6 | parameter 'CSR_BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:7 | parameter 'ISO_BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:8 | parameter 'DMA_ADDR_BITS' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:9 | parameter 'DMA_FIRST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:10 | parameter 'DMA_LAST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:12 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:12 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:12 | input port 'external_fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:12 | input port 'csr_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:12 | input port 'csr_write_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:13 | input port 'csr_addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:13 | input port 'csr_wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:13 | input port 'csr_wstrb_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:14 | output port 'csr_ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:14 | output port 'csr_error_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:14 | output port 'csr_rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:14 | output port 'irq_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:14 | output port 'error_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:15 | output port 'araddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:15 | output port 'awaddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:15 | output port 'arlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:15 | output port 'awlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'arsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'awsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'arburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'awburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'arid_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:16 | output port 'awid_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'arlock_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'awlock_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'arcache_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'awcache_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'arqos_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'awqos_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'arregion_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:17 | output port 'awregion_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:18 | output port 'arprot_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:18 | output port 'awprot_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:18 | output port 'aruser_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:18 | output port 'awuser_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:18 | output port 'wuser_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'arvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'awvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'wvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'wlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'rready_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:19 | output port 'bready_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:20 | output port 'wdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:20 | output port 'wstrb_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'arready_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'awready_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'wready_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'rvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'bvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:21 | input port 'rlast_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:22 | input port 'rdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:22 | input port 'rresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:22 | input port 'bresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:22 | input port 'rid_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:22 | input port 'bid_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:23 | input port 'ddr_fence_ack_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:23 | input port 'ddr_idle_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:23 | input port 'ddr_commit_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:24 | input port 'ddr_commit_addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:24 | input port 'ddr_commit_epoch_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:25 | output port 'isolate_req_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:25 | output port 'isolation_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:25 | output port 'recovery_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:26 | output port 'epoch_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:26 | output port 'suppressed_r_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:26 | output port 'suppressed_b_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:27 | output port 'status_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:27 | output port 'owner_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:27 | output port 'fault_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:28 | output port 'action_index_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:28 | output port 'action_count_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:28 | output port 'boundary_idle_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:29 | input port 'a_broadcast_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:30 | input port 'cnn_int8_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:31 | input port 'dma_opt_i' must start with i_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:32 | output port 'comp_active_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:32 | output port 'job_start_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:32 | output port 'job_done_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:32 | output port 'read_pending_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:32 | output port 'write_pending_o' must start with o_ |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:36 | sequential state 'reset_release' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:36 | sequential state 'reset_release' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:49 | assigned signal 'csr_ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:50 | assigned signal 'csr_error_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:51 | assigned signal 'csr_rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:54 | sequential state 'mmio_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:55 | sequential state 'mmio_write_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:55 | sequential state 'mmio_addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:55 | sequential state 'mmio_wdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:55 | sequential state 'mmio_wstrb_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:55 | sequential state 'mmio_resp_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:56 | sequential state 'mmio_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:56 | sequential state 'mmio_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:58 | sequential state 'mmio_resp_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:61 | sequential state 'mmio_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:62 | sequential state 'mmio_resp_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:63 | sequential state 'mmio_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:64 | sequential state 'mmio_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:67 | sequential state 'mmio_pend_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:68 | sequential state 'mmio_write_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:69 | sequential state 'mmio_addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:70 | sequential state 'mmio_wdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:71 | sequential state 'mmio_wstrb_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:82 | assigned signal 'boundary_idle_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:86 | sequential state 'clean_sample' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:86 | sequential state 'epoch_reset_done' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:86 | sequential state 'epoch_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:86 | sequential state 'ack_previous' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:87 | sequential state 'clean_sample' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:88 | sequential state 'epoch_reset_done' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:88 | sequential state 'ack_previous' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:90 | sequential state 'epoch_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'arsize_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'awsize_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'arburst_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'awburst_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'arid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:93 | assigned signal 'awid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:96 | assigned signal 'arlock_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:96 | assigned signal 'awlock_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:96 | assigned signal 'arcache_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:96 | assigned signal 'awcache_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:97 | assigned signal 'arqos_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:97 | assigned signal 'awqos_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:97 | assigned signal 'arregion_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:97 | assigned signal 'awregion_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:98 | assigned signal 'arprot_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:98 | assigned signal 'awprot_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:98 | assigned signal 'aruser_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:98 | assigned signal 'awuser_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_platform_wrapper.sv:98 | assigned signal 'wuser_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_scratchpad.sv:1 | parameter 'WORDS' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_scratchpad.sv:1 | parameter 'AW' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_scratchpad.sv:1 | parameter 'TECH' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'sync_clear_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'we_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'waddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:2 | input port 'wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:3 | input port 'ce_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:3 | input port 're_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:3 | input port 'raddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:4 | output port 'rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:4 | output port 'rvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_scratchpad.sv:9 | assigned signal 'rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_scratchpad.sv:11 | sequential state 'rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_scratchpad.sv:11 | sequential state 'visible_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_scratchpad.sv:12 | sequential state 'rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_scratchpad.sv:12 | sequential state 'visible_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_scratchpad.sv:13 | sequential state 'rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | npu_scratchpad.sv:13 | sequential state 'visible_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:2 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:2 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:2 | input port 'ce_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:2 | input port 'flush_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:2 | input port 'data_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:3 | input port 'valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:3 | input port 'lanes_i' must start with i_ |
| ERROR | NAM-TBL | npu_skew.sv:4 | output port 'data_o' must start with o_ |
| ERROR | NAM-TBL | npu_skew.sv:4 | output port 'valid_o' must start with o_ |
| ERROR | NAM-TBL | npu_skew.sv:6 | generate block 'skew' must be named gen_<function> |
| ERROR | NAM-TBL | npu_skew.sv:7 | assigned signal 'data_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_skew.sv:7 | assigned signal 'valid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_skew.sv:11 | sequential state 'delay_data' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:11 | sequential state 'delay_valid' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:13 | sequential state 'delay_data' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:13 | sequential state 'delay_valid' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:14 | sequential state 'delay_data' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:15 | sequential state 'delay_valid' must be named reg_<name> |
| ERROR | NAM-TBL | npu_skew.sv:20 | assigned signal 'data_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_skew.sv:20 | assigned signal 'valid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_sram_macro.sv:2 | parameter 'WORDS' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_sram_macro.sv:3 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:3 | input port 'we_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:3 | input port 'waddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:3 | input port 'wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:3 | input port 'wmask_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:4 | input port 'rce_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:4 | input port 're_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:4 | input port 'raddr_i' must start with i_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:4 | output port 'rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_sram_macro.sv:9 | sequential state 'memory' must be named reg_<name> |
| ERROR | NAM-TBL | npu_sram_macro.sv:10 | sequential state 'read_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_sram_macro.sv:12 | assigned signal 'rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:2 | parameter 'CSR_BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:2 | parameter 'ISO_BASE' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:2 | parameter 'SRAM_TECH' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:3 | parameter 'ENABLE_PINGPONG' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:4 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:4 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:4 | input port 'external_fault_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:5 | input port 'csr_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:5 | input port 'csr_write_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:5 | input port 'csr_addr_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:5 | input port 'csr_wdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:5 | input port 'csr_wstrb_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:6 | output port 'csr_ready_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:6 | output port 'csr_error_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:6 | output port 'csr_rdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:6 | output port 'irq_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:7 | input port 'dma_addr_bits_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:7 | input port 'ram_first_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:7 | input port 'ram_last_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:7 | input port 'ram_region_valid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:8 | input port 'stage_ready_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:8 | input port 'compute_ce_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:9 | output port 'araddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:9 | output port 'awaddr_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:9 | output port 'arlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:9 | output port 'awlen_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'arsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'awsize_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'arburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'awburst_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'arid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:10 | output port 'awid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'arvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'awvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'wvalid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'wlast_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'rready_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:11 | output port 'bready_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'arready_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'awready_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'wready_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'rvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'bvalid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:12 | input port 'rlast_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:13 | input port 'rdata_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:13 | input port 'rresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:13 | input port 'bresp_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:13 | input port 'rid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:13 | input port 'bid_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:14 | output port 'wdata_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:14 | output port 'wstrb_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:15 | input port 'fabric_isolated_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:15 | input port 'domain_reset_done_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:15 | input port 'old_responses_blocked_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:16 | output port 'isolate_req_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:16 | output port 'isolation_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:16 | output port 'recovery_ack_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:17 | output port 'mon_stage_valid_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:17 | output port 'mon_stage_accept_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:17 | output port 'mon_owner_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:17 | output port 'mon_fault_hold_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:18 | output port 'mon_kind_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:18 | output port 'mon_tile_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:18 | output port 'mon_chunk_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:18 | output port 'mon_index_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:18 | output port 'mon_job_id_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:19 | output port 'mon_addr_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:19 | output port 'mon_bytes_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:20 | output port 'mon_rows_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:20 | output port 'mon_cols_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:20 | output port 'mon_valid_k_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:21 | output port 'mon_clear_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:21 | output port 'mon_last_k_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:21 | output port 'mon_last_tile_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:21 | output port 'mon_protocol_fault_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:21 | output port 'mon_job_done_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_status_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_error_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_irqstatus_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_irqmask_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_actioncount_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_csrindex_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:22 | output port 'mon_reject_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:23 | input port 'cnn_int8_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:24 | input port 'a_broadcast_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:25 | input port 'dma_opt_i' must start with i_ |
| ERROR | NAM-TBL | npu_top.sv:26 | output port 'mon_dma_pipe_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:27 | output port 'mon_comp_active_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:27 | output port 'mon_job_start_o' must start with o_ |
| ERROR | NAM-TBL | npu_top.sv:40 | localparam 'AB_WORDS' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:41 | localparam 'AB_AW' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | npu_top.sv:48 | assigned signal 'mon_dma_pipe_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:50 | assigned signal 'csr_ready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:51 | assigned signal 'csr_error_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:52 | assigned signal 'csr_rdata_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:53 | assigned signal 'mon_actioncount_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:53 | assigned signal 'mon_csrindex_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:54 | assigned signal 'mon_job_done_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:55 | assigned signal 'mon_comp_active_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:56 | assigned signal 'mon_job_start_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | npu_top.sv:123 | sequential state 'a_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:123 | sequential state 'b_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:123 | sequential state 'c_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:123 | sequential state 'computed_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:123 | sequential state 'dma_opt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:125 | sequential state 'dma_opt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:126 | sequential state 'dma_opt_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:127 | sequential state 'a_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:127 | sequential state 'b_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:127 | sequential state 'c_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:127 | sequential state 'computed_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:129 | sequential state 'a_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:129 | sequential state 'b_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:131 | sequential state 'a_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:131 | sequential state 'b_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:131 | sequential state 'computed_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:132 | sequential state 'c_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:133 | sequential state 'a_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:133 | sequential state 'b_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:133 | sequential state 'c_valid_q' must be named reg_<name> |
| ERROR | NAM-TBL | npu_top.sv:133 | sequential state 'computed_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:4 | parameter 'BASE_ADDR' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:6 | input port 'clk_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:7 | input port 'rst_ni' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:9 | input port 's_axil_awaddr_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:10 | input port 's_axil_awvalid_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:11 | output port 's_axil_awready_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:13 | input port 's_axil_wdata_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:14 | input port 's_axil_wstrb_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:15 | input port 's_axil_wvalid_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:16 | output port 's_axil_wready_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:18 | output port 's_axil_bresp_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:19 | output port 's_axil_bvalid_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:20 | input port 's_axil_bready_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:22 | input port 's_axil_araddr_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:23 | input port 's_axil_arvalid_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:24 | output port 's_axil_arready_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:26 | output port 's_axil_rdata_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:27 | output port 's_axil_rresp_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:28 | output port 's_axil_rvalid_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:29 | input port 's_axil_rready_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:31 | output port 'csr_valid_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:32 | output port 'csr_write_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:33 | output port 'csr_addr_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:34 | output port 'csr_wdata_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:35 | output port 'csr_wstrb_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:36 | input port 'csr_ready_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:37 | input port 'csr_error_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:38 | input port 'csr_rdata_i' must start with i_ |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:40 | localparam 'ST_IDLE' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:45 | assigned signal 's_axil_awready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:46 | assigned signal 's_axil_wready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:47 | assigned signal 's_axil_arready_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:49 | assigned signal 'csr_valid_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:50 | assigned signal 'csr_write_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:51 | assigned signal 'csr_addr_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:54 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:55 | sequential state 'is_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:56 | sequential state 'aw_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:57 | sequential state 'w_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:58 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:59 | sequential state 'csr_wdata_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:60 | sequential state 'csr_wstrb_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:61 | sequential state 's_axil_bvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:62 | sequential state 's_axil_bresp_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:63 | sequential state 's_axil_rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:64 | sequential state 's_axil_rdata_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:65 | sequential state 's_axil_rresp_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:73 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:74 | sequential state 'aw_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:77 | sequential state 'csr_wdata_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:78 | sequential state 'csr_wstrb_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:79 | sequential state 'w_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:82 | sequential state 'aw_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:83 | sequential state 'w_have_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:84 | sequential state 'is_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:85 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:87 | sequential state 'addr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:88 | sequential state 'csr_wstrb_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:89 | sequential state 'is_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:90 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:97 | sequential state 's_axil_bvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:98 | sequential state 's_axil_bresp_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:100 | sequential state 's_axil_rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:101 | sequential state 's_axil_rdata_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:102 | sequential state 's_axil_rresp_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:104 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:110 | sequential state 's_axil_bvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:111 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:113 | sequential state 's_axil_rvalid_o' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_axil_bridge.sv:114 | sequential state 'state_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:9 | parameter 'CLK_FREQ_HZ' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:10 | parameter 'DMA_ADDR_BITS' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:11 | parameter 'DMA_FIRST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:12 | parameter 'DMA_LAST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:14 | input port 'aclk' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:15 | input port 'aresetn' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:18 | input port 's_axil_awaddr' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:19 | input port 's_axil_awprot' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:20 | input port 's_axil_awvalid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:21 | output port 's_axil_awready' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:22 | input port 's_axil_wdata' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:23 | input port 's_axil_wstrb' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:24 | input port 's_axil_wvalid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:25 | output port 's_axil_wready' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:26 | output port 's_axil_bresp' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:27 | output port 's_axil_bvalid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:28 | input port 's_axil_bready' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:29 | input port 's_axil_araddr' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:30 | input port 's_axil_arprot' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:31 | input port 's_axil_arvalid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:32 | output port 's_axil_arready' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:33 | output port 's_axil_rdata' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:34 | output port 's_axil_rresp' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:35 | output port 's_axil_rvalid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:36 | input port 's_axil_rready' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:39 | output port 'm_axi_dma_awid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:40 | output port 'm_axi_dma_awaddr' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:41 | output port 'm_axi_dma_awlen' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:42 | output port 'm_axi_dma_awsize' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:43 | output port 'm_axi_dma_awburst' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:44 | output port 'm_axi_dma_awlock' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:45 | output port 'm_axi_dma_awcache' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:46 | output port 'm_axi_dma_awprot' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:47 | output port 'm_axi_dma_awqos' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:48 | output port 'm_axi_dma_awvalid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:49 | input port 'm_axi_dma_awready' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:50 | output port 'm_axi_dma_wdata' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:51 | output port 'm_axi_dma_wstrb' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:52 | output port 'm_axi_dma_wlast' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:53 | output port 'm_axi_dma_wvalid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:54 | input port 'm_axi_dma_wready' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:55 | input port 'm_axi_dma_bid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:56 | input port 'm_axi_dma_bresp' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:57 | input port 'm_axi_dma_bvalid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:58 | output port 'm_axi_dma_bready' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:59 | output port 'm_axi_dma_arid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:60 | output port 'm_axi_dma_araddr' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:61 | output port 'm_axi_dma_arlen' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:62 | output port 'm_axi_dma_arsize' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:63 | output port 'm_axi_dma_arburst' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:64 | output port 'm_axi_dma_arlock' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:65 | output port 'm_axi_dma_arcache' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:66 | output port 'm_axi_dma_arprot' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:67 | output port 'm_axi_dma_arqos' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:68 | output port 'm_axi_dma_arvalid' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:69 | input port 'm_axi_dma_arready' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:70 | input port 'm_axi_dma_rid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:71 | input port 'm_axi_dma_rdata' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:72 | input port 'm_axi_dma_rresp' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:73 | input port 'm_axi_dma_rlast' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:74 | input port 'm_axi_dma_rvalid' must start with i_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:75 | output port 'm_axi_dma_rready' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:78 | output port 'irq_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:79 | output port 'leds_o' must start with o_ |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:118 | assigned signal 'm_axi_dma_araddr' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:119 | assigned signal 'm_axi_dma_awaddr' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:121 | assigned signal 'csr_ready' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:122 | assigned signal 'csr_error' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:123 | assigned signal 'csr_rdata' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:250 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:251 | sequential state 'w_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:251 | sequential state 'ar_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:252 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:253 | sequential state 'w_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:253 | sequential state 'ar_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:255 | sequential state 'aw_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:256 | sequential state 'w_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:257 | sequential state 'ar_sent_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:276 | sequential state 'ext_ready_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:277 | sequential state 'ext_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:278 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:279 | sequential state 'hw_measuring_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:280 | sequential state 'cur_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:281 | sequential state 'cur_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:281 | sequential state 'cur_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:281 | sequential state 'cur_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:281 | sequential state 'cur_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:281 | sequential state 'last_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:282 | sequential state 'last_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:282 | sequential state 'last_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:282 | sequential state 'last_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:282 | sequential state 'last_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:282 | sequential state 'sum_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:283 | sequential state 'sum_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:283 | sequential state 'sum_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:283 | sequential state 'sum_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:285 | sequential state 'ext_ready_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:287 | sequential state 'last_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:288 | sequential state 'last_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:288 | sequential state 'last_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:288 | sequential state 'last_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:288 | sequential state 'last_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:288 | sequential state 'sum_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:289 | sequential state 'sum_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:289 | sequential state 'sum_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:289 | sequential state 'sum_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:292 | sequential state 'hw_measuring_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:293 | sequential state 'cur_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:294 | sequential state 'cur_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:295 | sequential state 'cur_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:296 | sequential state 'cur_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:297 | sequential state 'cur_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:300 | sequential state 'hw_measuring_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:301 | sequential state 'last_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:302 | sequential state 'last_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:303 | sequential state 'last_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:304 | sequential state 'last_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:305 | sequential state 'last_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:306 | sequential state 'sum_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:307 | sequential state 'sum_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:308 | sequential state 'sum_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:309 | sequential state 'sum_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:311 | sequential state 'cur_tot_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:312 | sequential state 'cur_comp_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:313 | sequential state 'cur_rd_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:314 | sequential state 'cur_wr_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:315 | sequential state 'cur_ovl_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:320 | sequential state 'ext_ready_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:321 | sequential state 'ext_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:322 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:324 | sequential state 'ext_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:328 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:329 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:330 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:331 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:332 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:333 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:334 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:335 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:336 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:337 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:338 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:339 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:340 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:341 | sequential state 'ext_rdata_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:342 | sequential state 'ext_err_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:351 | localparam 'LED_HOLD_TICKS' must be LPARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:366 | sequential state 'hb_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:367 | sequential state 'leds_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:369 | sequential state 'k' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:369 | sequential state 'led_hold_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:370 | sequential state 'hb_cnt_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:371 | sequential state 'leds_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:373 | sequential state 'k' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:374 | sequential state 'led_hold_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:375 | sequential state 'leds_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:377 | sequential state 'led_hold_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:378 | sequential state 'leds_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:380 | sequential state 'leds_q' must be named reg_<name> |
| ERROR | NAM-TBL | zedboard_npu_subsys.sv:386 | assigned signal 'leds_o' must be named w_<name> (or be an o_ port) |
| ERROR | NAM-TBL | zedboard_npu_subsys_v.v:3 | parameter 'CLK_FREQ_HZ' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys_v.v:4 | parameter 'DMA_ADDR_BITS' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys_v.v:5 | parameter 'DMA_FIRST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys_v.v:6 | parameter 'DMA_LAST' must be PARA_<UPPERCASE> |
| ERROR | NAM-TBL | zedboard_npu_subsys_v.v:138 | output port 'leds_o' must start with o_ |
| ERROR | P14 | npu_axi_dma.sv:269 | system task $stable is for verification sources only |
| ERROR | P14 | npu_axi_dma.sv:271 | system task $stable is for verification sources only |
| ERROR | P14 | npu_axi_isolation.sv:110 | system task $stable is for verification sources only |
| ERROR | P14 | npu_axi_isolation.sv:111 | system task $stable is for verification sources only |
| ERROR | P14 | npu_axi_isolation.sv:112 | system task $stable is for verification sources only |
| ERROR | P14 | npu_compute.sv:66 | system task $stable is for verification sources only |
| ERROR | P14 | npu_controller.sv:196 | system task $stable is for verification sources only |
| ERROR | P14 | npu_pe.sv:31 | system task $stable is for verification sources only |
| ERROR | P14 | npu_scratchpad.sv:17 | system task $stable is for verification sources only |
| ERROR | P14 | npu_skew.sv:23 | system task $stable is for verification sources only |
| ERROR | P14 | npu_sram_macro.sv:15 | system task $stable is for verification sources only |
| ERROR | P19 | npu_axi_dma.sv:251 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:251 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:253 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:253 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:256 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:256 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:258 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:258 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:264 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:264 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:265 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:265 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:267 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:267 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:270 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:270 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:272 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_dma.sv:272 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:110 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:110 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:111 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:111 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:112 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:112 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:113 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:113 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:114 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:114 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:116 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:116 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:118 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:118 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:120 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:120 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:122 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:122 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:123 | SVA construct in the RTL source set |
| ERROR | P19 | npu_axi_isolation.sv:123 | SVA construct in the RTL source set |
| ERROR | P19 | npu_compute.sv:65 | SVA construct in the RTL source set |
| ERROR | P19 | npu_compute.sv:65 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:193 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:193 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:195 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:195 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:197 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:197 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:199 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:199 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:200 | SVA construct in the RTL source set |
| ERROR | P19 | npu_controller.sv:200 | SVA construct in the RTL source set |
| ERROR | P19 | npu_pe.sv:30 | SVA construct in the RTL source set |
| ERROR | P19 | npu_pe.sv:30 | SVA construct in the RTL source set |
| ERROR | P19 | npu_platform_wrapper.sv:142 | SVA construct in the RTL source set |
| ERROR | P19 | npu_platform_wrapper.sv:142 | SVA construct in the RTL source set |
| ERROR | P19 | npu_platform_wrapper.sv:144 | SVA construct in the RTL source set |
| ERROR | P19 | npu_platform_wrapper.sv:144 | SVA construct in the RTL source set |
| ERROR | P19 | npu_scratchpad.sv:16 | SVA construct in the RTL source set |
| ERROR | P19 | npu_scratchpad.sv:16 | SVA construct in the RTL source set |
| ERROR | P19 | npu_skew.sv:22 | SVA construct in the RTL source set |
| ERROR | P19 | npu_skew.sv:22 | SVA construct in the RTL source set |
| ERROR | P19 | npu_sram_macro.sv:14 | SVA construct in the RTL source set |
| ERROR | P19 | npu_sram_macro.sv:14 | SVA construct in the RTL source set |
| ERROR | P19 | npu_sram_macro.sv:15 | SVA construct in the RTL source set |
| ERROR | P19 | npu_sram_macro.sv:15 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:155 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:155 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:157 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:157 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:158 | SVA construct in the RTL source set |
| ERROR | P19 | npu_top.sv:158 | SVA construct in the RTL source set |
| ERROR | P20 | npu_array.sv:8 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_array.sv:11 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:63 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:65 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:66 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:67 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:68 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:69 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:70 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:71 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:87 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:90 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:91 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:103 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:106 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:107 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:108 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:109 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:112 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_dma.sv:114 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:27 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:28 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:34 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:36 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:37 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:38 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:56 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_axi_isolation.sv:58 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_collector.sv:8 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_collector.sv:9 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_collector.sv:10 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_collector.sv:11 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_collector.sv:13 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_compute.sv:20 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_compute.sv:21 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:36 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:38 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:39 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:40 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:41 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:42 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:43 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:45 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_controller.sv:46 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:40 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:43 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:44 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:45 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:46 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:47 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:48 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:49 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:50 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:51 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:52 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:53 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:56 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:57 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:58 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:59 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:60 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:61 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:62 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:63 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:66 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:67 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:70 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:73 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:74 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:76 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:143 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:145 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:146 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_csr.sv:147 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_isolation_guard.sv:14 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_isolation_guard.sv:15 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_isolation_guard.sv:16 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_isolation_guard.sv:17 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_isolation_guard.sv:18 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:37 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:46 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:47 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:76 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:78 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:79 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:80 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:81 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:84 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_platform_wrapper.sv:141 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_scratchpad.sv:6 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:29 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:30 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:31 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:32 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:33 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:34 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:35 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:36 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:37 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:38 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:39 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:42 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:43 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:44 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | npu_top.sv:46 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:81 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:87 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:89 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:90 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:91 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:93 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:94 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:96 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:97 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:98 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:99 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:100 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:102 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:103 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:112 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:114 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:115 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:116 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:244 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:247 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:248 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:272 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P20 | zedboard_npu_subsys.sv:355 | 'wire' declaration for an ordinary signal; use logic (TYP-04) |
| ERROR | P21 | npu_controller.sv:9 | two-state type 'bit' is not allowed |
| ERROR | P21 | npu_top.sv:3 | two-state type 'bit' is not allowed |
| ERROR | P22 | npu_pe.sv:6 | signed declaration, cast or literal 'signed' |
| ERROR | P22 | npu_pe.sv:8 | signed declaration, cast or literal 'signed' |
| ERROR | P22 | npu_pe.sv:10 | signed declaration, cast or literal 'signed' |
| ERROR | P22 | npu_pe.sv:12 | signed declaration, cast or literal 'signed' |
| ERROR | P26 | npu_axi_dma.sv:251 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:253 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:256 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:258 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:264 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:265 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:267 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:270 | non-synthesizable statement |
| ERROR | P26 | npu_axi_dma.sv:272 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:110 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:111 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:112 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:113 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:114 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:116 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:118 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:120 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:122 | non-synthesizable statement |
| ERROR | P26 | npu_axi_isolation.sv:123 | non-synthesizable statement |
| ERROR | P26 | npu_compute.sv:65 | non-synthesizable statement |
| ERROR | P26 | npu_controller.sv:193 | non-synthesizable statement |
| ERROR | P26 | npu_controller.sv:195 | non-synthesizable statement |
| ERROR | P26 | npu_controller.sv:197 | non-synthesizable statement |
| ERROR | P26 | npu_controller.sv:199 | non-synthesizable statement |
| ERROR | P26 | npu_controller.sv:200 | non-synthesizable statement |
| ERROR | P26 | npu_pe.sv:30 | non-synthesizable statement |
| ERROR | P26 | npu_platform_wrapper.sv:142 | non-synthesizable statement |
| ERROR | P26 | npu_platform_wrapper.sv:144 | non-synthesizable statement |
| ERROR | P26 | npu_scratchpad.sv:16 | non-synthesizable statement |
| ERROR | P26 | npu_skew.sv:22 | non-synthesizable statement |
| ERROR | P26 | npu_top.sv:155 | non-synthesizable statement |
| ERROR | P26 | npu_top.sv:157 | non-synthesizable statement |
| ERROR | PAR-01 | m_cnn_postproc.sv:22 | localparam 'LPARA_MULT' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | m_zed_ctrl_csr.sv:40 | localparam 'LPARA_AXI_RESP_OKAY' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | m_zed_ctrl_csr.sv:41 | localparam 'LPARA_AXI_RESP_SLVERR' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | m_zed_ctrl_csr.sv:42 | localparam 'LPARA_AXI_RESP_DECERR' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_axi_dma.sv:10 | parameter 'RD_MAX_OUT' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_axi_dma.sv:26 | localparam 'IDLE' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_axi_dma.sv:26 | localparam 'IDLE' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | npu_controller.sv:9 | parameter 'ENABLE_PINGPONG' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_controller.sv:25 | localparam 'IDLE' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_controller.sv:25 | localparam 'IDLE' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | npu_csr.sv:8 | parameter 'BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_csr.sv:23 | localparam 'IDLE' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_csr.sv:23 | localparam 'IDLE' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | npu_isolation_guard.sv:4 | parameter 'BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:5 | parameter 'SRAM_TECH' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:6 | parameter 'CSR_BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:7 | parameter 'ISO_BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:8 | parameter 'DMA_ADDR_BITS' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:9 | parameter 'DMA_FIRST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_platform_wrapper.sv:10 | parameter 'DMA_LAST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_scratchpad.sv:1 | parameter 'WORDS' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_scratchpad.sv:1 | parameter 'AW' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_scratchpad.sv:1 | parameter 'TECH' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_sram_macro.sv:2 | parameter 'WORDS' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:2 | parameter 'CSR_BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:2 | parameter 'ISO_BASE' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:2 | parameter 'SRAM_TECH' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:3 | parameter 'ENABLE_PINGPONG' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:40 | localparam 'AB_WORDS' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:40 | localparam 'AB_WORDS' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | npu_top.sv:41 | localparam 'AB_AW' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | npu_top.sv:41 | localparam 'AB_AW' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | zedboard_axil_bridge.sv:4 | parameter 'BASE_ADDR' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_axil_bridge.sv:40 | localparam 'ST_IDLE' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | zedboard_axil_bridge.sv:40 | localparam 'ST_IDLE' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:9 | parameter 'CLK_FREQ_HZ' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:10 | parameter 'DMA_ADDR_BITS' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:11 | parameter 'DMA_FIRST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:12 | parameter 'DMA_LAST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:351 | localparam 'LED_HOLD_TICKS' must be declared 'localparam logic [31:0] LPARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys.sv:351 | localparam 'LED_HOLD_TICKS' must be in the parameter port list, directly after the parameters |
| ERROR | PAR-01 | zedboard_npu_subsys_v.v:3 | parameter 'CLK_FREQ_HZ' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys_v.v:4 | parameter 'DMA_ADDR_BITS' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys_v.v:5 | parameter 'DMA_FIRST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-01 | zedboard_npu_subsys_v.v:6 | parameter 'DMA_LAST' must be declared 'parameter logic [31:0] PARA_<NAME>' |
| ERROR | PAR-02 | m_csr_sync_fifo.sv:9 | 'PARA_DATA_W' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | m_csr_sync_fifo.sv:10 | 'PARA_DEPTH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | m_zed_ctrl_csr.sv:23 | 'PARA_AXI_OUTSTANDING_MODE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | m_zed_ctrl_csr.sv:27 | 'PARA_AXI_RD_DEPTH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | m_zed_ctrl_csr.sv:31 | 'PARA_AXI_WR_DEPTH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | m_zed_ctrl_csr.sv:35 | 'PARA_WRITE_STROBE_MODE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_axi_dma.sv:10 | 'RD_MAX_OUT' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_controller.sv:9 | 'ENABLE_PINGPONG' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_csr.sv:8 | 'BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_isolation_guard.sv:4 | 'BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:5 | 'SRAM_TECH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:6 | 'CSR_BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:7 | 'ISO_BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:8 | 'DMA_ADDR_BITS' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:9 | 'DMA_FIRST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_platform_wrapper.sv:10 | 'DMA_LAST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_scratchpad.sv:1 | 'WORDS' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_scratchpad.sv:1 | 'AW' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_scratchpad.sv:1 | 'TECH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_sram_macro.sv:2 | 'WORDS' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_top.sv:2 | 'CSR_BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_top.sv:2 | 'ISO_BASE' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_top.sv:2 | 'SRAM_TECH' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | npu_top.sv:3 | 'ENABLE_PINGPONG' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_axil_bridge.sv:4 | 'BASE_ADDR' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys.sv:9 | 'CLK_FREQ_HZ' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys.sv:10 | 'DMA_ADDR_BITS' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys.sv:11 | 'DMA_FIRST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys.sv:12 | 'DMA_LAST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys_v.v:3 | 'CLK_FREQ_HZ' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys_v.v:4 | 'DMA_ADDR_BITS' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys_v.v:5 | 'DMA_FIRST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | PAR-02 | zedboard_npu_subsys_v.v:6 | 'DMA_LAST' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order |
| ERROR | R-019 | m_zed_ctrl_csr.sv:274 | if / else-if chain with 3 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_axi_dma.sv:139 | if / else-if chain with 3 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_controller.sv:136 | if / else-if chain with 5 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_csr.sv:128 | if / else-if chain with 9 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_csr.sv:231 | if / else-if chain with 3 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_platform_wrapper.sv:58 | if / else-if chain with 3 conditions: write it as case or casez (R-019) |
| ERROR | R-019 | npu_scratchpad.sv:11 | if / else-if chain with 3 conditions: write it as case or casez (R-019) |
| ERROR | SEC-8.1 | npu_array.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_axi_dma.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_axi_isolation.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_collector.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_compute.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_controller.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_csr.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_isolation_guard.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_pe.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_platform_wrapper.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_scratchpad.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_skew.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_sram_macro.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | npu_top.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | zedboard_axil_bridge.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | zedboard_npu_subsys.sv:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEC-8.1 | zedboard_npu_subsys_v.v:1 | `timescale 1ns/1ps is missing (section 8.1) |
| ERROR | SEQ-01 | npu_platform_wrapper.sv:36 | blocking assignment to 'core_reset_n' in always_ff; use <= |
| ERROR | SEQ-01 | zedboard_axil_bridge.sv:70 | blocking assignment to 'aw_now' in always_ff; use <= |
| ERROR | SEQ-01 | zedboard_npu_subsys.sv:351 | blocking assignment to 'LED_HOLD_TICKS' in always_ff; use <= |
| ERROR | TYP-02 | npu_array.sv:3 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_array.sv:3 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_array.sv:4 | input port 'ce_row_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_array.sv:4 | input port 'flush_row_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_array.sv:4 | input port 'clear_acc_row_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_array.sv:5 | input port 'a_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_array.sv:5 | input port 'b_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_array.sv:5 | input port 'av_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_array.sv:5 | input port 'bv_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_array.sv:6 | output port 'accumulators_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_dma.sv:11 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:11 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:11 | input port 'abort_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:11 | input port 'isolation_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:11 | input port 'recover_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:12 | input port 'pipe_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:13 | input port 'cmd_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:13 | input port 'cmd_write_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:13 | input port 'cmd_addr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:13 | input port 'cmd_bytes_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:14 | output port 'done_valid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:14 | output port 'done_ok_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:14 | output port 'done_quiesced_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:14 | input port 'done_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:16 | input port 'c_data_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:16 | input port 'c_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:17 | output port 'awaddr_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:17 | output port 'awlen_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:18 | output port 'awsize_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:18 | output port 'awburst_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:18 | output port 'arid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:18 | output port 'awid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:19 | output port 'awvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:19 | output port 'wvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:19 | output port 'wlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:19 | output port 'rready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:19 | output port 'bready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'arready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'awready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'wready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'rvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'bvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:20 | input port 'rlast_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:21 | input port 'rdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:21 | input port 'rresp_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_axi_dma.sv:21 | input port 'bresp_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:21 | input port 'rid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:21 | input port 'bid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:23 | output port 'mon_ar_owned_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:23 | output port 'mon_aw_owned_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:23 | output port 'mon_wlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_dma.sv:23 | output port 'mon_final_b_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'isolate_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'isolation_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'recover_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'commit_idle_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:10 | input port 'receiver_reset_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:12 | input port 'u_awaddr_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:12 | input port 'u_awlen_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'u_awvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'u_wvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'u_wlast_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'u_rready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'u_bready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:13 | input port 'rvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_arready_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_awready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_wready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_rvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_bvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'u_rlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:15 | output port 'rready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:16 | output port 'u_rdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:16 | output port 'u_rresp_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:16 | output port 'u_bresp_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:16 | output port 'u_rid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:16 | output port 'u_bid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:17 | output port 'araddr_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:17 | output port 'awaddr_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:17 | output port 'arlen_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:17 | output port 'awlen_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:18 | output port 'arvalid_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:18 | output port 'awvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:18 | output port 'wvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:18 | output port 'wlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:18 | output port 'bready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:19 | output port 'wdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:19 | output port 'wstrb_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:20 | input port 'awready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:20 | input port 'wready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:20 | input port 'bvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:20 | input port 'rlast_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:21 | input port 'bresp_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:21 | input port 'rid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:21 | input port 'bid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:22 | output port 'clean_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:22 | output port 'dropped_b_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_axi_isolation.sv:23 | output port 'read_pending_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_axi_isolation.sv:23 | output port 'write_pending_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'sync_clear_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'start_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'cnn_int8_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'rows_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_collector.sv:2 | input port 'accumulators_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_collector.sv:3 | output port 'done_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_collector.sv:3 | input port 'done_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'sync_clear_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'ce_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'start_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:7 | input port 'clear_acc_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:8 | input port 'rows_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:8 | input port 'cols_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:8 | input port 'k_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:9 | input port 'a_data_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:9 | input port 'b_data_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:9 | input port 'a_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:9 | input port 'b_valid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:10 | output port 'done_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_compute.sv:10 | input port 'done_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_compute.sv:12 | output port 'accumulators_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'start_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'soft_reset_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'stage_ready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'isolation_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'recover_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'external_fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:10 | input port 'k_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:11 | input port 'a_broadcast_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:11 | input port 'cnn_int8_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:11 | input port 'n_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:12 | input port 'trim_k_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:13 | input port 'm_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:13 | input port 'a_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:13 | input port 'b_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:13 | input port 'c_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:14 | input port 'dma_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:14 | input port 'compute_ready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:14 | input port 'collect_ready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:15 | input port 'dma_done_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_controller.sv:15 | input port 'dma_ok_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:15 | input port 'dma_quiesced_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:15 | input port 'compute_done_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:15 | input port 'collect_done_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:16 | output port 'dma_write_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:16 | output port 'compute_start_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:16 | output port 'collect_start_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:17 | output port 'abort_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:17 | output port 'stage_valid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:17 | output port 'stage_accept_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:17 | output port 'owner_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:17 | output port 'hold_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:18 | output port 'job_done_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:18 | output port 'job_error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:18 | output port 'fault_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:18 | output port 'reset_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:18 | output port 'recovery_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:19 | output port 'index_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:19 | output port 'tile_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:19 | output port 'chunk_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:21 | output port 'cols_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:22 | output port 'last_k_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:22 | output port 'last_tile_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:23 | output port 'rd_bank_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:23 | output port 'bg_busy_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_controller.sv:23 | output port 'bg_advance_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:9 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:9 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:9 | input port 'isolate_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:10 | input port 'valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:10 | input port 'write_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:10 | input port 'addr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:10 | input port 'wdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:10 | input port 'wstrb_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:11 | output port 'error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:12 | input port 'dma_addr_bits_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:12 | input port 'ram_first_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:12 | input port 'ram_last_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:12 | input port 'ram_region_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'soft_reset_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'idle_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'busy_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'quiesce_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'fault_hold_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:13 | output port 'irq_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:14 | output port 'n_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:14 | output port 'k_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:14 | output port 'job_id_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:14 | output port 'action_count_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:14 | output port 'action_index_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:15 | output port 'b_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:15 | output port 'c_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'stage_advance_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'job_done_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'job_error_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'reset_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:16 | input port 'recovery_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:17 | input port 'engine_error_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:18 | output port 'monitor_status_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_csr.sv:18 | output port 'monitor_error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:18 | output port 'monitor_pending_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:18 | output port 'monitor_mask_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:18 | output port 'monitor_reject_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_csr.sv:19 | input port 'a_broadcast_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:20 | input port 'cnn_int8_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_csr.sv:21 | output port 'a_broadcast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:5 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:5 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:5 | input port 'fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:5 | input port 'protocol_fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:5 | input port 'recovery_ack_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:6 | input port 'valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:6 | input port 'write_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:6 | input port 'addr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:6 | input port 'wdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:6 | input port 'wstrb_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:8 | input port 'ar_fire_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:8 | input port 'rlast_fire_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:8 | input port 'aw_fire_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:8 | input port 'b_fire_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:9 | input port 'fabric_isolated_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_isolation_guard.sv:9 | input port 'domain_reset_done_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:9 | input port 'old_responses_blocked_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:10 | output port 'isolation_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:10 | output port 'recover_req_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:11 | output port 'reads_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_isolation_guard.sv:11 | output port 'writes_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:5 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_pe.sv:5 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:5 | input port 'ce_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:5 | input port 'flush_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:5 | input port 'clear_acc_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:6 | input port 'signed' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_pe.sv:6 | input port 'b_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:7 | input port 'av_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_pe.sv:7 | input port 'bv_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:8 | output port 'b_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_pe.sv:9 | output port 'bv_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:12 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:12 | input port 'external_fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:12 | input port 'csr_write_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:14 | output port 'csr_ready_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:14 | output port 'csr_error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:14 | output port 'csr_rdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:14 | output port 'irq_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:14 | output port 'error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:15 | output port 'araddr_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:15 | output port 'awaddr_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:15 | output port 'arlen_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:15 | output port 'awlen_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'arsize_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'awsize_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'arburst_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'awburst_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'arid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:16 | output port 'awid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'arlock_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'awlock_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'arcache_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'awcache_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'arqos_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'awqos_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'arregion_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:17 | output port 'awregion_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:18 | output port 'arprot_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:18 | output port 'awprot_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:18 | output port 'aruser_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:18 | output port 'awuser_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:18 | output port 'wuser_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'arvalid_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'awvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'wvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'wlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'rready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:19 | output port 'bready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:20 | output port 'wdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:20 | output port 'wstrb_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:21 | input port 'awready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:21 | input port 'wready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:21 | input port 'rvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:21 | input port 'bvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:21 | input port 'rlast_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:22 | input port 'bresp_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:22 | input port 'rid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:22 | input port 'bid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:23 | input port 'ddr_idle_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:23 | input port 'ddr_commit_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:25 | output port 'isolate_req_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:25 | output port 'isolation_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:25 | output port 'recovery_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:26 | output port 'suppressed_r_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:26 | output port 'suppressed_b_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:27 | output port 'status_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:27 | output port 'owner_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:27 | output port 'fault_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:28 | output port 'action_index_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:28 | output port 'action_count_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:28 | output port 'boundary_idle_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:32 | output port 'comp_active_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:32 | output port 'job_start_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:32 | output port 'job_done_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:32 | output port 'read_pending_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_platform_wrapper.sv:32 | output port 'write_pending_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'sync_clear_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'we_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'waddr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_scratchpad.sv:2 | input port 'wdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_scratchpad.sv:3 | input port 'ce_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_scratchpad.sv:3 | input port 're_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_scratchpad.sv:3 | input port 'raddr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_skew.sv:2 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_skew.sv:2 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_skew.sv:2 | input port 'ce_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_skew.sv:2 | input port 'flush_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_skew.sv:2 | input port 'data_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_skew.sv:3 | input port 'valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_skew.sv:3 | input port 'lanes_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_skew.sv:4 | output port 'data_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_skew.sv:4 | output port 'valid_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_sram_macro.sv:3 | input port 'we_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_sram_macro.sv:4 | input port 're_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_sram_macro.sv:4 | output port 'rdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:4 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:4 | input port 'rst_ni' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:4 | input port 'external_fault_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:5 | input port 'csr_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:5 | input port 'csr_write_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:5 | input port 'csr_addr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:5 | input port 'csr_wdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:5 | input port 'csr_wstrb_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:6 | output port 'csr_error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:7 | input port 'dma_addr_bits_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:7 | input port 'ram_first_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:7 | input port 'ram_last_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:7 | input port 'ram_region_valid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:8 | input port 'stage_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:8 | input port 'compute_ce_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:9 | output port 'araddr_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:9 | output port 'awaddr_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:9 | output port 'arlen_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:9 | output port 'awlen_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'arsize_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'awsize_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'arburst_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'awburst_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'arid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:10 | output port 'awid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'arvalid_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'awvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'wvalid_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'wlast_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'rready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:11 | output port 'bready_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'arready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'awready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'wready_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'rvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'bvalid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:12 | input port 'rlast_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:13 | input port 'rdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:13 | input port 'rresp_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:13 | input port 'bresp_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:13 | input port 'rid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:13 | input port 'bid_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:14 | output port 'wdata_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:14 | output port 'wstrb_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:15 | input port 'fabric_isolated_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:15 | input port 'domain_reset_done_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:15 | input port 'old_responses_blocked_i' must be declared 'input wire' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:16 | output port 'isolate_req_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:16 | output port 'isolation_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:16 | output port 'recovery_ack_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:17 | output port 'mon_stage_valid_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:17 | output port 'mon_stage_accept_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:17 | output port 'mon_owner_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:17 | output port 'mon_fault_hold_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:18 | output port 'mon_kind_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:18 | output port 'mon_tile_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:18 | output port 'mon_chunk_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:18 | output port 'mon_index_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:18 | output port 'mon_job_id_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:19 | output port 'mon_addr_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:19 | output port 'mon_bytes_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:20 | output port 'mon_rows_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:20 | output port 'mon_cols_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:20 | output port 'mon_valid_k_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:21 | output port 'mon_clear_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:21 | output port 'mon_last_k_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:21 | output port 'mon_last_tile_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:21 | output port 'mon_protocol_fault_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:21 | output port 'mon_job_done_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_status_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_error_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_irqstatus_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_irqmask_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_actioncount_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_csrindex_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:22 | output port 'mon_reject_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | npu_top.sv:23 | input port 'cnn_int8_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:24 | input port 'a_broadcast_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:25 | input port 'dma_opt_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | npu_top.sv:26 | output port 'mon_dma_pipe_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:27 | output port 'mon_comp_active_o' must be declared 'output logic' (found 'wire') |
| ERROR | TYP-02 | npu_top.sv:27 | output port 'mon_job_start_o' must be declared 'output logic' (found 'no type') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:6 | input port 'clk_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:7 | input port 'rst_ni' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:9 | input port 's_axil_awaddr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:10 | input port 's_axil_awvalid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:13 | input port 's_axil_wdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:14 | input port 's_axil_wstrb_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:15 | input port 's_axil_wvalid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:20 | input port 's_axil_bready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:22 | input port 's_axil_araddr_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:23 | input port 's_axil_arvalid_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:29 | input port 's_axil_rready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:36 | input port 'csr_ready_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:37 | input port 'csr_error_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_axil_bridge.sv:38 | input port 'csr_rdata_i' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:14 | input port 'aclk' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:15 | input port 'aresetn' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:18 | input port 's_axil_awaddr' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:19 | input port 's_axil_awprot' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:20 | input port 's_axil_awvalid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:22 | input port 's_axil_wdata' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:23 | input port 's_axil_wstrb' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:24 | input port 's_axil_wvalid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:28 | input port 's_axil_bready' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:29 | input port 's_axil_araddr' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:30 | input port 's_axil_arprot' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:31 | input port 's_axil_arvalid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:36 | input port 's_axil_rready' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:49 | input port 'm_axi_dma_awready' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:54 | input port 'm_axi_dma_wready' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:55 | input port 'm_axi_dma_bid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:56 | input port 'm_axi_dma_bresp' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:57 | input port 'm_axi_dma_bvalid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:69 | input port 'm_axi_dma_arready' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:70 | input port 'm_axi_dma_rid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:71 | input port 'm_axi_dma_rdata' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:72 | input port 'm_axi_dma_rresp' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:73 | input port 'm_axi_dma_rlast' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys.sv:74 | input port 'm_axi_dma_rvalid' must be declared 'input wire' (found 'logic') |
| ERROR | TYP-02 | zedboard_npu_subsys_v.v:138 | output port 'leds_o' must be declared 'output logic' (found 'wire') |
| WARN | CMT-01 | m_cnn_postproc.sv:26 | no functional comment before this process |
| WARN | CMT-01 | m_cnn_postproc.sv:42 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:52 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:64 | no functional comment before this assign group |
| WARN | CMT-01 | m_cnn_postproc.sv:68 | no functional comment before this process |
| WARN | CMT-01 | m_cnn_postproc.sv:74 | no functional comment before this assign group |
| WARN | CMT-01 | m_csr_sync_fifo.sv:30 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:166 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:169 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:172 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:263 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:285 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:297 | no functional comment before this assign group |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:304 | no functional comment before this process |
| WARN | CMT-01 | m_zed_ctrl_csr.sv:312 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:73 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:81 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:92 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:95 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:98 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:110 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_dma.sv:116 | no functional comment before this process |
| WARN | CMT-01 | npu_axi_isolation.sv:40 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_isolation.sv:44 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_isolation.sv:49 | no functional comment before this assign group |
| WARN | CMT-01 | npu_axi_isolation.sv:60 | no functional comment before this process |
| WARN | CMT-01 | npu_axi_isolation.sv:64 | no functional comment before this process |
| WARN | CMT-01 | npu_collector.sv:14 | no functional comment before this assign group |
| WARN | CMT-01 | npu_collector.sv:29 | no functional comment before this process |
| WARN | CMT-01 | npu_compute.sv:22 | no functional comment before this assign group |
| WARN | CMT-01 | npu_compute.sv:32 | no functional comment before this process |
| WARN | CMT-01 | npu_controller.sv:48 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:50 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:58 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:64 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:75 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:83 | no functional comment before this assign group |
| WARN | CMT-01 | npu_controller.sv:93 | no functional comment before this process |
| WARN | CMT-01 | npu_csr.sv:78 | no functional comment before this assign group |
| WARN | CMT-01 | npu_csr.sv:90 | no functional comment before this process |
| WARN | CMT-01 | npu_csr.sv:120 | no functional comment before this process |
| WARN | CMT-01 | npu_csr.sv:150 | no functional comment before this process |
| WARN | CMT-01 | npu_csr.sv:215 | no functional comment before this process |
| WARN | CMT-01 | npu_isolation_guard.sv:20 | no functional comment before this assign group |
| WARN | CMT-01 | npu_isolation_guard.sv:23 | no functional comment before this process |
| WARN | CMT-01 | npu_isolation_guard.sv:31 | no functional comment before this process |
| WARN | CMT-01 | npu_pe.sv:14 | no functional comment before this process |
| WARN | CMT-01 | npu_platform_wrapper.sv:35 | no functional comment before this process |
| WARN | CMT-01 | npu_platform_wrapper.sv:49 | no functional comment before this assign group |
| WARN | CMT-01 | npu_platform_wrapper.sv:53 | no functional comment before this process |
| WARN | CMT-01 | npu_platform_wrapper.sv:82 | no functional comment before this assign group |
| WARN | CMT-01 | npu_platform_wrapper.sv:85 | no functional comment before this process |
| WARN | CMT-01 | npu_platform_wrapper.sv:93 | no functional comment before this assign group |
| WARN | CMT-01 | npu_scratchpad.sv:9 | no functional comment before this assign group |
| WARN | CMT-01 | npu_scratchpad.sv:10 | no functional comment before this process |
| WARN | CMT-01 | npu_skew.sv:10 | no functional comment before this process |
| WARN | CMT-01 | npu_skew.sv:20 | no functional comment before this assign group |
| WARN | CMT-01 | npu_sram_macro.sv:8 | no functional comment before this process |
| WARN | CMT-01 | npu_sram_macro.sv:12 | no functional comment before this assign group |
| WARN | CMT-01 | npu_top.sv:48 | no functional comment before this assign group |
| WARN | CMT-01 | npu_top.sv:50 | no functional comment before this assign group |
| WARN | CMT-01 | npu_top.sv:122 | no functional comment before this process |
| WARN | CMT-01 | zedboard_axil_bridge.sv:45 | no functional comment before this assign group |
| WARN | CMT-01 | zedboard_axil_bridge.sv:49 | no functional comment before this assign group |
| WARN | CMT-01 | zedboard_axil_bridge.sv:53 | no functional comment before this process |
| WARN | CMT-01 | zedboard_npu_subsys.sv:118 | no functional comment before this assign group |
| WARN | CMT-01 | zedboard_npu_subsys.sv:121 | no functional comment before this assign group |
| WARN | CMT-01 | zedboard_npu_subsys.sv:249 | no functional comment before this process |
| WARN | CMT-01 | zedboard_npu_subsys.sv:275 | no functional comment before this process |
| WARN | CMT-01 | zedboard_npu_subsys.sv:365 | no functional comment before this process |
| WARN | CMT-01 | zedboard_npu_subsys.sv:386 | no functional comment before this assign group |
| WARN | HIE-02 | m_zed_ctrl_csr.sv:14 | module has instances and also logic; a structural top should contain instances only (HIE-02) |
| WARN | HIE-02 | npu_collector.sv:1 | module has instances and also logic; a structural top should contain instances only (HIE-02) |
| WARN | HIE-02 | zedboard_npu_subsys.sv:1 | module has instances and also logic; a structural top should contain instances only (HIE-02) |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:35 | parameter 'PARA_WRITE_STROBE_MODE' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:96 | signal 'reg_axi_rr_read' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:97 | signal 'reg_axi_accept_read' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:135 | signal 'w_write_candidate' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:136 | signal 'w_issue_read' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:137 | signal 'w_issue_write' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:142 | signal 'reg_axi_rr_read_nxt' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | m_zed_ctrl_csr.sv:370 | process label 'p_com_reg_read_decode' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_axi_dma.sv:13 | port 'cmd_write_i' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_axi_dma.sv:15 | port 'buffer_we_o' spells out 'buffer'; NAM-08 writes 'buf' |
| WARN | NAM-08 | npu_axi_dma.sv:15 | port 'buffer_word_o' spells out 'buffer'; NAM-08 writes 'buf' |
| WARN | NAM-08 | npu_axi_dma.sv:15 | port 'buffer_data_o' spells out 'buffer'; NAM-08 writes 'buf' |
| WARN | NAM-08 | npu_axi_dma.sv:31 | signal 'read_pending_q' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_axi_dma.sv:31 | signal 'error_q' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_axi_dma.sv:112 | signal 'next_addr_w' spells out 'next'; NAM-08 writes 'nxt' |
| WARN | NAM-08 | npu_axi_dma.sv:114 | signal 'next_left_w' spells out 'next'; NAM-08 writes 'nxt' |
| WARN | NAM-08 | npu_axi_isolation.sv:10 | port 'receiver_reset_i' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_axi_isolation.sv:23 | port 'read_pending_o' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_axi_isolation.sv:23 | port 'write_pending_o' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_axi_isolation.sv:27 | signal 'read_active' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_collector.sv:13 | signal 'row_write' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_controller.sv:9 | parameter 'ENABLE_PINGPONG' spells out 'enable'; NAM-08 writes 'en' |
| WARN | NAM-08 | npu_controller.sv:10 | port 'soft_reset_i' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_controller.sv:16 | port 'dma_write_o' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_controller.sv:18 | port 'job_error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_controller.sv:18 | port 'reset_ack_o' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_controller.sv:19 | port 'error_code_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_controller.sv:19 | port 'index_o' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_controller.sv:20 | port 'address_o' spells out 'address'; NAM-08 writes 'addr' |
| WARN | NAM-08 | npu_controller.sv:43 | signal 'k_rem_next_w' spells out 'next'; NAM-08 writes 'nxt' |
| WARN | NAM-08 | npu_controller.sv:45 | signal 'n_rem_next_w' spells out 'next'; NAM-08 writes 'nxt' |
| WARN | NAM-08 | npu_controller.sv:46 | signal 'm_rem_next_w' spells out 'next'; NAM-08 writes 'nxt' |
| WARN | NAM-08 | npu_csr.sv:10 | port 'write_i' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_csr.sv:11 | port 'error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_csr.sv:13 | port 'soft_reset_o' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_csr.sv:14 | port 'action_index_o' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_csr.sv:16 | port 'job_error_i' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_csr.sv:16 | port 'reset_ack_i' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_csr.sv:17 | port 'engine_error_i' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_csr.sv:18 | port 'monitor_status_o' spells out 'status'; NAM-08 writes 'sts' |
| WARN | NAM-08 | npu_csr.sv:18 | port 'monitor_error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_csr.sv:27 | signal 'index_q' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_csr.sv:27 | signal 'index_d' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_csr.sv:28 | signal 'soft_reset_q' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_csr.sv:69 | signal 'validation_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_csr.sv:69 | signal 'status_word' spells out 'status'; NAM-08 writes 'sts' |
| WARN | NAM-08 | npu_csr.sv:75 | signal 'legal_write' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_isolation_guard.sv:6 | port 'write_i' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_isolation_guard.sv:7 | port 'error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_isolation_guard.sv:9 | port 'domain_reset_done_i' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_isolation_guard.sv:17 | signal 'control_ok' spells out 'control'; NAM-08 writes 'ctrl' |
| WARN | NAM-08 | npu_platform_wrapper.sv:12 | port 'csr_write_i' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_platform_wrapper.sv:14 | port 'csr_error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_platform_wrapper.sv:14 | port 'error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_platform_wrapper.sv:27 | port 'status_o' spells out 'status'; NAM-08 writes 'sts' |
| WARN | NAM-08 | npu_platform_wrapper.sv:28 | port 'action_index_o' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_platform_wrapper.sv:32 | port 'read_pending_o' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_platform_wrapper.sv:32 | port 'write_pending_o' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_platform_wrapper.sv:37 | signal 'core_reset_n' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_platform_wrapper.sv:38 | signal 'mmio_write_q' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_platform_wrapper.sv:46 | signal 'core_csr_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_platform_wrapper.sv:83 | signal 'epoch_reset_done' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_sram_macro.sv:7 | signal 'read_q' spells out 'read'; NAM-08 writes 'rd' |
| WARN | NAM-08 | npu_top.sv:3 | parameter 'ENABLE_PINGPONG' spells out 'enable'; NAM-08 writes 'en' |
| WARN | NAM-08 | npu_top.sv:5 | port 'csr_write_i' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_top.sv:6 | port 'csr_error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_top.sv:15 | port 'domain_reset_done_i' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_top.sv:18 | port 'mon_index_o' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_top.sv:22 | port 'mon_status_o' spells out 'status'; NAM-08 writes 'sts' |
| WARN | NAM-08 | npu_top.sv:22 | port 'mon_error_o' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_top.sv:29 | signal 'soft_reset' spells out 'reset'; NAM-08 writes 'rst' |
| WARN | NAM-08 | npu_top.sv:30 | signal 'csr_index' spells out 'index'; NAM-08 writes 'idx' |
| WARN | NAM-08 | npu_top.sv:31 | signal 'error_code' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_top.sv:32 | signal 'dma_write' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | npu_top.sv:34 | signal 'buffer_we' spells out 'buffer'; NAM-08 writes 'buf' |
| WARN | NAM-08 | npu_top.sv:42 | signal 'iso_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_top.sv:43 | signal 'npu_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | npu_top.sv:44 | signal 'iso_select' spells out 'select'; NAM-08 writes 'sel' |
| WARN | NAM-08 | zedboard_axil_bridge.sv:32 | port 'csr_write_o' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | zedboard_axil_bridge.sv:37 | port 'csr_error_i' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | zedboard_npu_subsys.sv:82 | signal 'csr_write' spells out 'write'; NAM-08 writes 'wr' |
| WARN | NAM-08 | zedboard_npu_subsys.sv:82 | signal 'csr_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | zedboard_npu_subsys.sv:91 | signal 'npu_csr_error' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-08 | zedboard_npu_subsys.sv:114 | signal 'status_w' spells out 'status'; NAM-08 writes 'sts' |
| WARN | NAM-08 | zedboard_npu_subsys.sv:114 | signal 'error_w' spells out 'error'; NAM-08 writes 'err' |
| WARN | NAM-TBL | npu_axi_dma.sv:116 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_axi_isolation.sv:60 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_axi_isolation.sv:64 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_collector.sv:26 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_collector.sv:29 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_compute.sv:32 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_controller.sv:93 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_csr.sv:90 | always_comb without a 'begin : p_com_<function>' label |
| WARN | NAM-TBL | npu_csr.sv:120 | always_comb without a 'begin : p_com_<function>' label |
| WARN | NAM-TBL | npu_csr.sv:150 | always_comb without a 'begin : p_com_<function>' label |
| WARN | NAM-TBL | npu_csr.sv:215 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_isolation_guard.sv:23 | always_comb without a 'begin : p_com_<function>' label |
| WARN | NAM-TBL | npu_isolation_guard.sv:31 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_pe.sv:14 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_platform_wrapper.sv:35 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_platform_wrapper.sv:53 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_platform_wrapper.sv:85 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_scratchpad.sv:10 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_skew.sv:10 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_sram_macro.sv:8 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | npu_top.sv:122 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | zedboard_axil_bridge.sv:53 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | zedboard_npu_subsys.sv:249 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | zedboard_npu_subsys.sv:275 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | NAM-TBL | zedboard_npu_subsys.sv:365 | always_ff without a 'begin : p_ff_<function>' label |
| WARN | PAR-03 | m_cnn_postproc.sv:57 | literal 32'd1863 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:58 | literal 32'd51 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:59 | literal 2'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:60 | literal 2'd3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_cnn_postproc.sv:75 | literal 8'd127 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:236 | literal 32'd12 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:239 | literal 32'd48 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:242 | literal 32'd34 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:245 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:249 | literal 32'd12 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:252 | literal 32'd48 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:255 | literal 32'd34 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | m_zed_ctrl_csr.sv:258 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_array.sv:13 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_array.sv:15 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_array.sv:18 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_array.sv:19 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:57 | literal 10'd512 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:58 | literal 8'd16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:76 | literal 3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:91 | literal 2'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:102 | literal 3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:139 | literal 512 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_dma.sv:272 | literal 2'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:40 | literal 3'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:42 | literal 5'd16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:80 | literal 9'd511 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:113 | literal 5'd16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:115 | literal 16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_axi_isolation.sv:122 | literal 3'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_collector.sv:8 | literal 64 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_collector.sv:13 | literal 2'd3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_collector.sv:33 | literal 5'd31 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_collector.sv:38 | literal 31 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_compute.sv:18 | literal 32 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_compute.sv:19 | literal 32 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_compute.sv:21 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_compute.sv:48 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_compute.sv:57 | literal 7'd16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:37 | literal 32'd7 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:38 | literal 32'd7 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:39 | literal 32'd63 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:40 | literal 32'd8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:41 | literal 32'd8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:42 | literal 32'd64 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:44 | literal 13'd64 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_controller.sv:45 | literal 13'd8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:50 | literal 8'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:51 | literal 21'd5439 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:52 | literal 1024 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:74 | literal 12'd96 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:92 | literal 16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:94 | literal 2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:95 | literal 4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_csr.sv:96 | literal 9 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:16 | literal 12'd16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:17 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:21 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:22 | literal 32'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:26 | literal 12'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:27 | literal 12'd8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:36 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_isolation_guard.sv:56 | literal 32'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_pe.sv:26 | literal 16 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_platform_wrapper.sv:93 | literal 3 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_skew.sv:9 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_skew.sv:15 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_skew.sv:20 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_top.sv:104 | literal 32 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_top.sv:148 | literal 63 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_top.sv:149 | literal 4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | npu_top.sv:152 | literal 8 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | zedboard_npu_subsys.sv:300 | literal 32'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | zedboard_npu_subsys.sv:360 | literal 32'd4 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | zedboard_npu_subsys.sv:361 | literal 32'd2 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | PAR-03 | zedboard_npu_subsys.sv:362 | literal 32'd9 may be a magic number (P10); name it with a parameter, localparam or enum member |
| WARN | SEQ-01 | m_csr_sync_fifo.sv:37 | always_ff clock 'i_clk' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_axi_dma.sv:116 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_axi_isolation.sv:60 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_axi_isolation.sv:64 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_collector.sv:26 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_collector.sv:29 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_compute.sv:32 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_controller.sv:93 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_csr.sv:215 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_isolation_guard.sv:31 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_pe.sv:14 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_platform_wrapper.sv:35 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_platform_wrapper.sv:53 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_platform_wrapper.sv:85 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_scratchpad.sv:10 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_skew.sv:10 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_sram_macro.sv:8 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | npu_top.sv:122 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | zedboard_axil_bridge.sv:53 | always_ff clock 'clk_i' is not named i_clk_<domain> |
| WARN | SEQ-01 | zedboard_npu_subsys.sv:249 | always_ff clock 'aclk' is not named i_clk_<domain> |
| WARN | SEQ-01 | zedboard_npu_subsys.sv:275 | always_ff clock 'aclk' is not named i_clk_<domain> |
| WARN | SEQ-01 | zedboard_npu_subsys.sv:365 | always_ff clock 'aclk' is not named i_clk_<domain> |

Rules failed: ARI-04, CMT-05, COM-07, FIL-01, FIL-04, FIL-05, FIL-06, NAM-09, NAM-TBL, P14, P19, P20, P21, P22, P26, PAR-01, PAR-02, R-019, SEC-8.1, SEQ-01, TYP-02
Rules warned: CMT-01, HIE-02, NAM-08, PAR-03
Rules clean: COM-02, COM-03, COM-04, COM-06, ENM-01, ENM-03, ENM-04, ENM-05, ENM-06, FIL-02, FIL-03, HIE-01, HIE-03, HIE-05, NAM-07, P1, P11, P12, P13, P17, P18, P2, P24, P25, P27, P29, P3, P30, P4, P6, P7, R-027, R-032, R-035, R-036, R-038, R-071, R-072, SCP-01, TYP-06
