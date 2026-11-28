// Integration overlay for the pinned Cheshire package, not a replacement SoC.
package cheshire_npu_cfg_pkg;
  function automatic cheshire_pkg::cheshire_cfg_t npu_cfg();
    cheshire_pkg::cheshire_cfg_t cfg=cheshire_pkg::DefaultCfg;
    cfg.AxiExtNumMst=1;
    cfg.RegExtNumSlv=2;cfg.RegExtNumRules=2;
    cfg.RegExtRegionIdx[0]=0;cfg.RegExtRegionStart[0]=64'h03010000;cfg.RegExtRegionEnd[0]=64'h03010100;
    cfg.RegExtRegionIdx[1]=1;cfg.RegExtRegionStart[1]=64'h03011000;cfg.RegExtRegionEnd[1]=64'h03011100;
    cfg.NumExtInIntrs=1;cfg.Clic=0;cfg.IrqRouter=0;
    cfg.AddrWidth=48;cfg.AxiDataWidth=64;cfg.AxiMstIdWidth=2;
    cfg.Dma=0;cfg.SerialLink=0;cfg.Vga=0;cfg.Usb=0;
    return cfg;
  endfunction
endpackage
