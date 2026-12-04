"""Normalize narrative spacing only; preserve code literals, paths and records."""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[2]
def normalize(text):
 pairs={'sections1–10':'sections 1–10','section9':'section 9','zero-point0':'zero-point = 0','K_TILE64':'K_TILE = 64',
 'ABI1.0':'ABI 1.0','AXI64':'AXI 64-bit','aligned8 B':'aligned 8 B','crossing4 KiB':'crossing 4 KiB',
 'exactly65 536':'exactly 65,536','gives67 072':'gives 67,072','combination1 024':'combination 1,024','produces794 624':'produces 794,624',
 'fused/K2048':'fused/K ≤ 2,048','all20':'all 20','+32-shape':'+ 32-shape','+11 integration':'+ 11 integration',
 'discovery=42 unit+9 INT':'discovery = 42 unit + 9 INT','crosscheck5':'crosscheck 5',';9 active':'; 9 active',';20 vector,23 live=20+3 stall,21 requests':'; 20 vector, 23 live = 20 + 3 stall, 21 requests',
 ';5 networks/10 jobs/56 tensors':'; 5 networks/10 jobs/56 tensors',';5 synthetic':'; 5 synthetic','+20 HAL':'+ 20 HAL','+200 trained':'+ 200 trained',
 'Crosscheck32':'Crosscheck 32','on60 000':'on 60,000','MLP8 epochs':'MLP 8 epochs','CNN6 epochs':'CNN 6 epochs','uses512':'uses 512',
 'preselects100':'preselects 100',',10/class':', 10/class','match:2 300':'match: 2,300',',400 GEMM':', 400 GEMM','subset100':'subset 100','all10 000':'all 10,000',
 'common100 MHz':'common 100 MHz','CSR0x':'CSR 0x','isolation0x':'isolation 0x','uncached[':'uncached [',
 'AXI addr48/data64/masterID2 fixed0':'AXI addr 48/data 64/master ID 2, fixed ID = 0',
 'PLIC0x':'PLIC 0x','/source58/hart0-M context0':'/source 58/hart 0-M context 0','CLINT0x':'CLINT 0x',
 'CSR25,8×8':'CSR 25, 8×8','collector32 write':'collector 32 write','in9 groups':'in 9 groups','report0 problem':'report 0 problem',
 'Python3.14.4':'Python 3.14.4','GCC15.2':'GCC 15.2','SystemC3.0.2':'SystemC 3.0.2','Verilator5.032':'Verilator 5.032','Yosys0.52':'Yosys 0.52',
 '|1000 |':'|1,000 |','|1300 |':'|1,300 |','Conv3valid8':'Conv 3×3 valid, 8 channels','Pool2→FC10':'Pool 2×2→FC 10'}
 for before,after in pairs.items():text=text.replace(before,after)
 lines=[];fenced=False
 for line in text.splitlines():
  if line.startswith('```'):fenced=not fenced
  if not fenced and line.startswith('|'):line='| '+' | '.join(cell.strip() for cell in line.strip('|').split('|'))+' |'
  lines.append(line)
 return '\n'.join(lines)+'\n'
if __name__=='__main__':
 p=ROOT/'PROJECT_STATUS_REPORT.md';p.write_text(normalize(p.read_text(encoding='utf-8')),encoding='utf-8')
