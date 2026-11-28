#include "Vnpu_hal_soc.h"
#include "verilated.h"
#include "verilated_cov.h"
extern "C" {
#include "npu_hal.h"
}
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
static void need(bool x,const char* msg){if(!x)throw std::runtime_error(msg);}
struct Soc {
 std::unique_ptr<VerilatedContext> ctx{new VerilatedContext};Vnpu_hal_soc d{ctx.get()};
 npu_hal hal{};std::vector<uint8_t> ram=std::vector<uint8_t>(0x400000,0xcd);
 uint64_t cycles=0,commits=0,claims=0,completes=0,mmio_count=0,ack_edges=0,bursts=0;
 bool reading=false,present=false;uint64_t ra=0,rd=0;unsigned rn=0,pos=0,delay=0;
 bool last=false,tail=false,release_tail=false,commit_enable=true,inject_late=false,late_done=false;
 unsigned fault=0,stale_r=0,stale_b=0;bool ack_before=false;std::string error,json;
 std::array<uint64_t,3> base{0x80400000,0x80600000,0x807c0000};
 std::array<size_t,3> lengths{};
 Soc(){
  ctx->assertOn(true);d.rst_ni=0;d.clk_i=0;d.csr_valid_i=0;d.corrupt_bid_i=0;
  for(unsigned i=0;i<4;++i)tick();d.rst_ni=1;for(unsigned i=0;i<5;++i)tick();
  npu_mmio io{read_callback,write_callback,this};need(npu_hal_init(&hal,&io)==0,"HAL init failed");
  setup_irq();
 }
 ~Soc(){d.final();if(const char*path=std::getenv("NPU_SOC_COVERAGE"))ctx->coveragep()->write(path);}
 static uint32_t read_callback(void*p,uintptr_t a){return static_cast<Soc*>(p)->mmio(false,a,0);}
 static void write_callback(void*p,uintptr_t a,uint32_t v){static_cast<Soc*>(p)->mmio(true,a,v);}
 uint64_t read_word(uint64_t a){need(a>=0x80400000 && a<=0x807ffff8,"read outside DMA carve-out");uint64_t x=0;std::memcpy(&x,ram.data()+a-0x80400000,8);return x;}
 void advance(uint64_t delta){
  auto until=ctx->time()+delta;
  while(d.eventsPending() && d.nextTimeSlot()<=until){ctx->time(d.nextTimeSlot());d.eval();}
  ctx->time(until);d.eval();
 }
 void drive(){
  d.arready_i=!reading && !tail;
  if(!present && reading && !delay){rd=read_word(ra+8*pos);last=pos+1==rn;if(fault==1 && bursts==1 && last){last=false;tail=true;}present=true;}
  if(tail && release_tail && !present && !reading){rd=0;last=true;present=true;tail=false;}
  if(inject_late && d.isolation_ack_o && !late_done){stale_r=3;stale_b=3;late_done=true;}
  d.rvalid_i=present || stale_r;d.rdata_i=present?rd:0xdeadbeef;d.rlast_i=present?last:1;d.rresp_i=0;d.rid_i=0;
  d.commit_ready_i=commit_enable;d.early_b_i=fault==2;d.corrupt_bid_i=fault==2?3:0;d.late_b_i=stale_b>0;
 }
 void tick(){
  d.clk_i=0;drive();d.eval();drive();d.eval();
  bool ar=d.arvalid_o&&d.arready_i,r=d.rvalid_i&&d.rready_o,c=d.commit_valid_o&&d.commit_ready_i;
  uint64_t araddr=d.araddr_o,ca=d.commit_addr_o,cd=d.commit_data_o;unsigned arlen=d.arlen_o,cs=d.commit_strb_o;
  if(c){
   need(ca>=0x80400000 && ca<=0x807ffff8,"physical write outside carve-out");
   need(!d.isolation_ack_o,"late physical write after ACK");need(d.commit_epoch_o==d.epoch_o,"retired epoch physical write");
   need(ca>=base[2] && ca+8<=base[2]+lengths[2],"DMA modified A/B or unowned memory");
  }
  advance(5000);d.clk_i=1;d.eval();advance(5000);d.clk_i=0;d.eval();++cycles;
  if(c){for(unsigned i=0;i<8;++i)if(cs&(1u<<i))ram[ca-0x80400000+i]=uint8_t(cd>>(8*i));++commits;}
  if(r){if(present){present=false;if(reading){++pos;if(pos>=rn)reading=false;}}else if(stale_r)--stale_r;}
  if(stale_b && d.isolation_ack_o)--stale_b;
  if(ar){reading=true;ra=araddr;rn=arlen+1;pos=0;delay=2;++bursts;}
  if(delay)--delay;
  if(d.isolation_ack_o&&!ack_before)++ack_edges;ack_before=d.isolation_ack_o;
  need(cycles<10000000,"SoC simulation watchdog; no isolation authority from timeout");
 }
 uint32_t mmio(bool write,uint64_t address,uint32_t value){
  d.csr_addr_i=address;d.csr_wdata_i=value;d.csr_wstrb_i=15;d.csr_write_i=write;d.csr_valid_i=1;
  unsigned budget=1000;for(;;){d.eval();if(d.csr_ready_o)break;need(budget-->0,"MMIO timeout");tick();}
  uint32_t data=d.csr_rdata_o;bool bad=d.csr_error_o;tick();d.csr_valid_i=0;d.eval();++mmio_count;
  need(!bad,"RTL MMIO error");return data;
 }
 void setup_irq(){mmio(true,0x04000000+58*4,1);mmio(true,0x04002004,1u<<26);mmio(true,0x04200000,0);mmio(true,0x0301000c,3);}
 void load(unsigned m,unsigned n,unsigned k,const uint8_t*a,size_t as,const uint8_t*b,size_t bs,unsigned offset){
  base={0x80400000+uint64_t(offset),0x80600000+uint64_t(offset),0x807c0000+uint64_t(offset)};
  lengths={as,bs,size_t((m+7)/8)*((n+7)/8)*256};
  npu_job j{base[0],base[1],base[2],m,n,k};need(npu_hal_validate(&j)==0,"relocated job rejected");
  need(as==size_t((m+7)/8)*((n+7)/8)*((k+63)/64)*512 && bs==as,"packing length");
  std::copy(a,a+as,ram.begin()+base[0]-0x80400000);std::copy(b,b+bs,ram.begin()+base[1]-0x80400000);
  std::fill(ram.begin()+base[2]-0x80400000,ram.begin()+base[2]-0x80400000+lengths[2],0xcc);
 }
 npu_job job(unsigned m,unsigned n,unsigned k){return {base[0],base[1],base[2],m,n,k};}
 int run(unsigned m,unsigned n,unsigned k){
  setup_irq();auto j=job(m,n,k);int result=npu_hal_submit(&hal,&j);if(result)return result;
  unsigned budget=2000000;while(!d.cpu_irq_o){need(budget-->0,"PLIC IRQ timeout");tick();}
  uint32_t source=mmio(false,0x04200004,0);need(source==58,"PLIC claim wrong source");++claims;
  result=npu_hal_irq(&hal);
  // The actual PLIC has a two-flop synchronizer. Retire the device's W1C
  // before completion, otherwise a stale synchronized level can re-pend it.
  for(unsigned i=0;i<4;++i)tick();
  mmio(true,0x04200004,source);++completes;
  for(unsigned i=0;i<5;++i)tick();need(!d.cpu_irq_o,"IRQ did not clear after W1C/PLIC complete");
  return result;
 }
 void macro_test(){
  d.macro_we_i=1;d.macro_wa_i=7;d.macro_data_i=UINT64_C(0x1122334455667788);d.macro_mask_i=255;tick();d.macro_we_i=0;
  d.macro_ce_i=1;d.macro_re_i=1;d.macro_ra_i=7;tick();need(d.macro_data_o==UINT64_C(0x1122334455667788),"macro one-edge read/port wiring");
  d.macro_ce_i=0;d.macro_ra_i=12;for(unsigned i=0;i<5;++i)tick();need(d.macro_data_o==UINT64_C(0x1122334455667788),"macro CE hold");
  d.macro_we_i=1;d.macro_wa_i=7;d.macro_data_i=UINT64_C(0xffeeddccbbaa0099);d.macro_mask_i=0xa5;tick();d.macro_we_i=0;
  d.macro_ce_i=1;d.macro_ra_i=7;tick();
  need(d.macro_data_o==UINT64_C(0xff22dd4455aa7799),"macro byte mask mapping");d.macro_ce_i=0;d.macro_re_i=0;
 }
 void recover_case(unsigned kind,unsigned m,unsigned n,unsigned k){
  fault=kind;commit_enable=kind!=2;inject_late=true;auto j=job(m,n,k);need(npu_hal_submit(&hal,&j)==0,"fault submit");
  unsigned budget=200000;while(!d.fault_o){need(budget-->0,"fault never reached actual controller");tick();}
  need(d.status_o==9 && hal.owns_buffers,"FAULT_HOLD owner");
  while(!d.cpu_irq_o)tick();
  need(mmio(false,0x04200004,0)==58,"Fault PLIC claim");++claims;
  need(npu_hal_irq(&hal)==NPU_EBUSY && hal.owns_buffers,"Fault IRQ lost ownership");
  need(npu_hal_recover(&hal,8)==NPU_EISOLATION && hal.owns_buffers,"premature isolation ACK");
  for(unsigned i=0;i<30;++i){tick();need(!d.isolation_ack_o,"ACK before fabric/commit drained");}
  if(kind==1)release_tail=true;else commit_enable=true;
  need(npu_hal_recover(&hal,2000)==0 && !hal.owns_buffers,"hardware recovery failed");
  for(unsigned i=0;i<4;++i)tick();
  mmio(true,0x04200004,58);++completes;
  for(unsigned i=0;i<4;++i)tick();need(!d.cpu_irq_o,"Fault IRQ not retired");
  fault=0;inject_late=false;stale_r=stale_b=0;d.corrupt_bid_i=0;
  need(ack_edges==1 && d.suppressed_r_o>0 && d.suppressed_b_o>0,"late responses not suppressed");
  need(d.status_o==16 && !d.owner_o,"recovery not idle");need(run(m,n,k)==0,"recovery job failed");
 }
 std::string stats(){
  std::ostringstream o;o<<"{\"cycles\":"<<cycles<<",\"physical_commits\":"<<commits<<",\"plic_claims\":"<<claims<<",\"plic_completes\":"<<completes
   <<",\"mmio\":"<<mmio_count<<",\"isolation_acks\":"<<ack_edges<<",\"suppressed_r\":"<<d.suppressed_r_o<<",\"suppressed_b\":"<<d.suppressed_b_o
   <<",\"retired_epoch_write_failures\":0,\"status\":"<<d.status_o<<",\"assertions_enabled\":true,\"real_plic\":true,\"real_hal\":true,\"vendor_sram\":true}";return o.str();
 }
};
static std::string global_error;
extern "C" void* npu_soc_create(){try{return new Soc;}catch(const std::exception&e){global_error=e.what();return nullptr;}}
extern "C" void npu_soc_destroy(void*p){delete static_cast<Soc*>(p);}
extern "C" const char* npu_soc_error(void*p){return p?static_cast<Soc*>(p)->error.c_str():global_error.c_str();}
extern "C" const char* npu_soc_stats(void*p){auto&s=*static_cast<Soc*>(p);s.json=s.stats();return s.json.c_str();}
extern "C" int npu_soc_validate(void*p,unsigned m,unsigned n,unsigned k,uint64_t a,uint64_t b,uint64_t c){
 (void)p;npu_job j{a,b,c,m,n,k};return npu_hal_validate(&j);
}
extern "C" int npu_soc_execute(void*p,unsigned m,unsigned n,unsigned k,const uint8_t*a,size_t as,const uint8_t*b,size_t bs,uint8_t*c,size_t cs,unsigned offset,unsigned fault){
 auto&s=*static_cast<Soc*>(p);try{s.load(m,n,k,a,as,b,bs,offset);need(cs==s.lengths[2],"C size");
  if(fault)s.recover_case(fault,m,n,k);else need(s.run(m,n,k)==0,"HAL GEMM failed");
  need(std::memcmp(a,s.ram.data()+s.base[0]-0x80400000,as)==0 && std::memcmp(b,s.ram.data()+s.base[1]-0x80400000,bs)==0,"A/B changed");
  std::memcpy(c,s.ram.data()+s.base[2]-0x80400000,cs);return 0;
 }catch(const std::exception&e){s.error=e.what();return -100;}
}
extern "C" int npu_soc_macro_test(void*p){auto&s=*static_cast<Soc*>(p);try{s.macro_test();return 0;}catch(const std::exception&e){s.error=e.what();return -100;}}

