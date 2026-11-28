read_db asic/build/placed_cts.odb
set b [ord::get_db_block]
foreach n {rlast_i {csr_addr_i[44]} {csr_addr_i[2]}} {puts "$n -> [$b findNet $n]"}
