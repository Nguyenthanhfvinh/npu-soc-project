"""ctypes transport to actual HAL C11 / RTL; contains no DUT arithmetic."""
import ctypes as C
import json,os,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'p3/01_golden_model_vectors'))
from golden_reference import pack_operands,unpack_c,sizes
RUNS=[]
class Platform:
 def __init__(self):
  self.lib=C.CDLL(os.environ.get('NPU_SOC_LIBRARY','/home/vinh/npu-tests/platform-build/libnpu_hal_soc.so'))
  l=self.lib;l.npu_soc_create.restype=C.c_void_p
  l.npu_soc_destroy.argtypes=[C.c_void_p]
  l.npu_soc_error.argtypes=[C.c_void_p];l.npu_soc_error.restype=C.c_char_p
  l.npu_soc_stats.argtypes=[C.c_void_p];l.npu_soc_stats.restype=C.c_char_p
  l.npu_soc_macro_test.argtypes=[C.c_void_p]
  l.npu_soc_validate.argtypes=[C.c_void_p,C.c_uint,C.c_uint,C.c_uint,C.c_uint64,C.c_uint64,C.c_uint64]
  l.npu_soc_execute.argtypes=[C.c_void_p,C.c_uint,C.c_uint,C.c_uint,C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_uint,C.c_uint]
  self.p=l.npu_soc_create()
  if not self.p:raise ValueError(l.npu_soc_error(None).decode())
 def close(self):
  if self.p:self.lib.npu_soc_destroy(self.p);self.p=None
 def __enter__(self):return self
 def __exit__(self,*exc):self.close()
 def check(self,r):
  if r:raise ValueError(self.lib.npu_soc_error(self.p).decode())
 def stats(self):return json.loads(self.lib.npu_soc_stats(self.p))
 def execute(self,m,n,k,a,b,*,offset=0,fault=0):
  c=C.create_string_buffer(sizes(m,n,k)['c_bytes'])
  self.check(self.lib.npu_soc_execute(self.p,m,n,k,a,len(a),b,len(b),c,len(c),offset,fault))
  return c.raw
 def validate(self,m,n,k,a,b,c):return self.lib.npu_soc_validate(self.p,m,n,k,a,b,c)
 def macro_test(self):self.check(self.lib.npu_soc_macro_test(self.p))
def hal_gemm(a,b,*,stalled=False):
 m,k=len(a),len(a[0]);n=len(b[0]);pa,pb=pack_operands(a,b)
 with Platform() as p:
  packed=p.execute(m,n,k,pa,pb);info=p.stats()
  info.update(m=m,n=n,k=k,physical_addresses=['0x80400000','0x80600000','0x807c0000'])
  RUNS.append(info)
  return unpack_c(packed,m,n,k),info
if __name__=='__main__':
 with Platform() as p:
  p.macro_test();print('macro PASS',p.stats(),flush=True)
  a,b=pack_operands([[2]],[[-3]])
  out=p.execute(1,1,1,a,b);print(unpack_c(out,1,1,1),p.stats(),flush=True)
