"""Compile actual bare-metal ELF and actual full CVA6/Cheshire RTL simulator."""
from pathlib import Path
import json,subprocess,sys
from elaborate import ROOT,SOC,OUT,NATIVE,sources
def run(args,name,timeout=900):
 log=OUT/(name+'.txt')
 with log.open('w') as stream:
  stream.write(repr(list(map(str,args)))+'\n');stream.flush();r=subprocess.run(list(map(str,args)),cwd=NATIVE,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
 if r.returncode:raise ValueError(name+' failed: '+log.read_text()[-5000:])
def build():
 fw=ROOT/'platform/cheshire_v0/firmware';build=Path.home()/'npu-tests/cheshire-boot-build';build.mkdir(exist_ok=True)
 include=ROOT/'p2/01_register_abi_interfaces/include';cpu=ROOT/'p3/02_quantized_mlp_cnn'
 args=['riscv64-unknown-elf-gcc','-std=c11','-O2','-g','-march=rv64imac_zicsr_zifencei','-mabi=lp64','-mcmodel=medany','-ffreestanding','-fno-builtin','-fno-stack-protector','-ffunction-sections','-fdata-sections','-nostdlib','-nostartfiles','-Wall','-Wextra','-Werror','-I'+str(include),'-I'+str(fw.parent),'-I'+str(cpu),'-T',fw/'cheshire_npu.ld',fw/'crt0.S',fw/'main.c',fw.parent/'npu_hal.c',cpu/'cpu_ops.c','-Wl,--gc-sections,-Map='+str(OUT/'firmware.map'),'-lgcc','-o',OUT/'firmware.elf']
 run(args,'firmware_build')
 run(['riscv64-unknown-elf-objcopy','-O','binary',OUT/'firmware.elf',OUT/'firmware.bin'],'firmware_binary')
 with (OUT/'firmware.dump').open('w') as f:subprocess.run(['riscv64-unknown-elf-objdump','-d',OUT/'firmware.elf'],stdout=f,check=True)
 if '--firmware' in sys.argv:return
 flist=sources()
 args=['verilator','--cc','--exe','--build','--timing','--assert','-Wno-fatal','-Wno-BLKANDNBLK','--top-module','npu_cheshire_soc','-f',flist,ROOT/'platform/cheshire_v0/cheshire_npu_cfg_pkg.sv',*sorted((ROOT/'p4/rtl').glob('*.sv')),ROOT/'p4/assertions/npu_assertions.sv',ROOT/'p4/platform_integration/RAMB36E2_verilator.v',*sorted(SOC.glob('*.sv')),SOC/'simulator.cpp','--Mdir',build,'-o','npu_cheshire','-CFLAGS','-std=c++17','-MAKEFLAGS','OPT_FAST=-O3 OPT_SLOW=-O1','-j','4']
 run(args,'soc_build',1800);print('Actual RV64 firmware + CVA6/Cheshire simulator built',build/'npu_cheshire',flush=True)
if __name__=='__main__':build()
