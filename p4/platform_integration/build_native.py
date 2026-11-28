"""Build actual HAL C11 + Verilated platform/PLIC/UNISIM into a C-callable library."""
from pathlib import Path
import os,subprocess,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];PLAT=ROOT/'platform/cheshire_v0';V=PLAT/'vendor'
def sources():
 reg=V/'register_interface/vendor/lowrisc_opentitan/src';prim=V/'opentitan_peripherals/src/prim';plic=PLAT/'generated/rv_plic/rtl'
 return [V/'common_cells/src/cf_math_pkg.sv',V/'register_interface/src/reg_intf.sv',prim/'rtl/prim_util_pkg.sv',plic/'rv_plic_reg_pkg.sv',
 reg/'prim_subreg_arb.sv',reg/'prim_subreg.sv',reg/'prim_subreg_ext.sv',V/'common_cells/src/sync.sv',
 prim/'prim_pulp_platform/prim_flop_2sync.sv',prim/'rtl/prim_max_tree.sv',
 plic/'rv_plic_reg_top.sv',plic/'rv_plic_gateway.sv',plic/'rv_plic_target.sv',plic/'rv_plic.sv',
 *sorted((ROOT/'p4/rtl').glob('*.sv')),ROOT/'p4/assertions/npu_assertions.sv',HERE/'RAMB36E2_verilator.v',HERE/'npu_hal_soc.sv']
def build(dest):
 from unisim_compat import generate
 generate()
 dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
 include=ROOT/'p2/01_register_abi_interfaces/include';hal=dest/'npu_hal.o'
 commands=[['gcc','-std=c11','-O2','-fPIC','-Wall','-Wextra','-Werror','-I'+str(include),'-c',str(PLAT/'npu_hal.c'),'-o',str(hal)],
 ['verilator','--cc','--exe','--build','--timing','--assert','--coverage-user','-Wno-fatal','--top-module','npu_hal_soc',
 '--Mdir',str(dest),'-o','libnpu_hal_soc.so','-I'+str(V/'common_cells/include'),'-I'+str(V/'register_interface/include'),
 *map(str,sources()),str(HERE/'hal_bridge.cpp'),'-CFLAGS','-std=c++17 -fPIC -I'+str(PLAT)+' -I'+str(include),
 '-LDFLAGS','-shared '+str(hal),'-MAKEFLAGS','OPT_FAST=-O3 OPT_SLOW=-O1','-j','2']]
 for i,cmd in enumerate(commands):
  r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=300)
  (dest/f'build_{i}.txt').write_text(repr(cmd)+'\n'+r.stdout+'\n'+r.stderr)
  if r.returncode:raise ValueError((r.stdout+r.stderr)[-12000:])
 return dest/'libnpu_hal_soc.so'
if __name__=='__main__':print(build(sys.argv[1]))
