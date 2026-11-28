# Runtime FCLK_CLK0 (PL clock) override for ZedBoard, applied after ps7_post_config.
# FCLK0 = IO_PLL (1000 MHz on this design: 33.333 MHz x FDIV 30) / div0 / div1, source = IO PLL.
# The PL is held in reset (SLCR.FPGA_RST_CTRL) while the divider changes, then released.
# Timing was closed at 100 MHz, so any lower frequency is setup-safe; hold is frequency independent.
proc zb_set_fclk0 {div0 div1} {
    if {$div0 < 1 || $div0 > 63 || $div1 < 1 || $div1 > 63} {
        error "FCLK0 divisors out of range (1..63): $div0 $div1"
    }
    set slcr_unlock 0xF8000008
    set slcr_lock   0xF8000004
    set fpga0_clk   0xF8000170
    set fpga_rst    0xF8000240
    mwr -force $slcr_unlock 0x0000DF0D
    set rst_old [mrd -force -value $fpga_rst]
    mwr -force $fpga_rst 0x0000000F                     ;# hold FCLK_RESET0..3 asserted
    after 1
    set old [mrd -force -value $fpga0_clk]
    # SRCSEL[5:4]=00 (IO PLL), DIVISOR0[13:8], DIVISOR1[25:20]
    set new [expr {($old & ~0x03F03F30) | ($div1 << 20) | ($div0 << 8)}]
    mwr -force $fpga0_clk $new
    after 1
    mwr -force $fpga_rst $rst_old                       ;# release PL reset (ps7_post_config left 0)
    mwr -force $slcr_lock 0x0000767B
    set rb [mrd -force -value $fpga0_clk]
    puts [format "  FCLK0_CTRL 0x%08X -> 0x%08X (div0=%d div1=%d => %.3f MHz)" \
          $old $rb $div0 $div1 [expr {1000.0 / $div0 / $div1}]]
}
