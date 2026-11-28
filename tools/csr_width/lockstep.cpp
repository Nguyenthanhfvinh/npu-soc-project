#include "Vcsr_width_miter.h"
#include "verilated.h"
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <vector>

static Vcsr_width_miter d;
static uint64_t cycles=0, jobs=0, accepted=0, rejected=0, bucket_cases=0;
static uint32_t rng=0x43535231;
static uint32_t random32(){rng=rng*1664525u+1013904223u;return rng;}
static void need(bool value,const char* why){if(!value)throw std::runtime_error(why);}
static void sample(){d.eval();need(!d.mismatch_o,"CSR before/after differs (including combinational/pre-edge outputs)");}
static void tick(){d.clk_i=0;sample();d.clk_i=1;sample();d.clk_i=0;sample();++cycles;}
static void region(unsigned i,uint64_t first,uint64_t last){
 d.ram_first_i[2*i]=uint32_t(first);d.ram_first_i[2*i+1]=uint32_t(first>>32);
 d.ram_last_i[2*i]=uint32_t(last);d.ram_last_i[2*i+1]=uint32_t(last>>32);
}
static void reset(){
 d.valid_i=0;d.write_i=0;d.addr_i=0;d.wdata_i=0;d.wstrb_i=15;d.isolate_i=0;
 d.stage_advance_i=0;d.job_done_i=0;d.job_error_i=0;d.fault_i=0;
 d.reset_ack_i=0;d.recovery_ack_i=0;d.engine_error_i=0;
 d.dma_addr_bits_i=64;d.ram_region_valid_i=1;
 for(unsigned i=0;i<3;++i)region(i,0,UINT64_MAX);
 d.rst_ni=0;tick();d.rst_ni=1;tick();
}
static void write(uint64_t addr,uint32_t value){d.valid_i=1;d.write_i=1;d.addr_i=addr;d.wdata_i=value;d.wstrb_i=15;tick();d.valid_i=0;}
struct Job{uint32_t m,n,k;uint64_t a,b,c;};
static uint32_t oracle(const Job& j,uint32_t& actions){
 actions=0;
 if(!j.m || j.m>1024 || !j.n || j.n>256 || !j.k || j.k>4096)return 1;
 uint64_t tiles=((uint64_t(j.m)+7)/8)*((uint64_t(j.n)+7)/8),q=(uint64_t(j.k)+63)/64;
 uint64_t count=tiles*(3*q+2);if(count>65536)return 1;
 std::array<uint64_t,3> base{j.a,j.b,j.c},length{tiles*q*512,tiles*q*512,tiles*256},last{};
 for(unsigned i=0;i<3;++i){
  if(base[i]%8)return 2;
  __uint128_t end=__uint128_t(base[i])+length[i]-1;
  if(end>UINT64_MAX)return 3;
  last[i]=uint64_t(end);
 }
 for(unsigned i=0;i<3;++i)for(unsigned z=i+1;z<3;++z)
  if(base[i]<=last[z] && base[z]<=last[i])return 4;
 if(!d.dma_addr_bits_i || d.dma_addr_bits_i>64)return 9;
 for(unsigned i=0;i<3;++i){
  if(d.dma_addr_bits_i<64 && (last[i]>>d.dma_addr_bits_i))return 9;
  bool allowed=false;
  for(unsigned z=0;z<3;++z)if((d.ram_region_valid_i>>z)&1){
   uint64_t first=uint64_t(d.ram_first_i[2*z])|(uint64_t(d.ram_first_i[2*z+1])<<32);
   uint64_t end=uint64_t(d.ram_last_i[2*z])|(uint64_t(d.ram_last_i[2*z+1])<<32);
   allowed|=base[i]>=first && last[i]<=end;
  }
  if(!allowed)return 9;
 }
 actions=uint32_t(count);return 0;
}
static void start(const Job& j){
 std::array<uint32_t,9> cfg{uint32_t(j.a),uint32_t(j.a>>32),uint32_t(j.b),uint32_t(j.b>>32),
  uint32_t(j.c),uint32_t(j.c>>32),j.m,j.n,j.k};
 for(unsigned i=0;i<9;++i)write(32+4*i,cfg[i]);
 if(j.m && j.m<=1024 && j.n && j.n<=256 && j.k && j.k<=4096)
  need(!d.math_mismatch_o,"Narrow tile/chunk/span/action arithmetic differs");
 uint32_t count=0,code=oracle(j,count);
 need(d.idle_o && !d.start_o,"Configuration changed acceptance latency");
 // START must still be accepted and snapshot on this same rising edge.
 write(4,1);++jobs;
 need(d.monitor_error_o==code,"Independent validation/error precedence differs");
 need(d.action_count_o==count,"Action cap/count differs");
 if(!code){
  ++accepted;need(d.start_o && d.busy_o && !d.idle_o,"Added START/BUSY latency");
  need(d.m_o==j.m && d.n_o==j.n && d.k_o==j.k && d.a_o==j.a && d.b_o==j.b && d.c_o==j.c,"Snapshot differs");
 }else{++rejected;need(!d.start_o && d.monitor_pending_o==2,"Invalid START accepted or IRQ delayed");}
 tick();need(!d.start_o,"START pulse changed duration");
}
static void job(const Job& j){reset();start(j);}
int main(int argc,char** argv){
 Verilated::commandArgs(argc,argv);
 try{
  const uint64_t A=0x100000000ull,B=0x200000000ull,C=0x300000000ull;
  const std::vector<uint32_t> ms{0,1,7,8,9,1023,1024,1025,2047,2048,0xffffffffu,0x80000001u,0xfffffc01u};
  const std::vector<uint32_t> ns{0,1,7,8,9,255,256,257,511,512,0xffffffffu,0x80000001u,0xffffff01u};
  const std::vector<uint32_t> ks{0,1,63,64,65,4095,4096,4097,8191,8192,0xffffffffu,0x80000001u,0xfffff001u};
  for(auto m:ms)for(auto n:ns)for(auto k:ks)job({m,n,k,A,B,C});
  job({128,256,2688,A,B,C});job({128,256,2689,A,B,C});
  job({1024,256,4096,A,B,C});
  for(uint32_t mt=1;mt<=128;++mt)for(uint32_t nt=1;nt<=32;++nt)for(uint32_t q=1;q<=64;++q){
   job({mt*8,nt*8,q*64,A,B,C});++bucket_cases;
  }
  for(unsigned which=0;which<3;++which)for(unsigned delta=0;delta<3;++delta){
   Job j{1,1,1,0x1000,0x2000,0x3000};uint64_t len=which==2?256:512;
   uint64_t high=UINT64_MAX-(len-1)+delta*8;
   if(which==0)j.a=high;else if(which==1)j.b=high;else j.c=high;
   job(j);
  }
  job({1,1,1,0,512,1024});job({1,1,1,0,504,1024});
  job({1,1,1,0x1000,0x1000,0x3000});job({1,1,1,0x1000,0x2000,0x1000});
  for(unsigned width:{0u,1u,32u,48u,63u,64u,65u,127u}){
   reset();d.dma_addr_bits_i=width;start({1,1,1,A,B,C});
  }
  reset();d.dma_addr_bits_i=48;start({1,1,1,(1ull<<48)-512,0x1000,0x2000});
  reset();d.dma_addr_bits_i=48;start({1,1,1,1ull<<48,0x1000,0x2000});
  reset();d.ram_region_valid_i=7;region(0,0x1000,0x11ff);region(1,0x2000,0x21ff);region(2,0x3000,0x30ff);
  start({1,1,1,0x1000,0x2000,0x3000});
  reset();d.ram_region_valid_i=0;start({1,1,1,0x1000,0x2000,0x3000});
  for(unsigned i=0;i<512;++i){
   Job j{1+random32()%1024,1+random32()%256,1+random32()%4096,A,B,C};
   if(i%4==0)j.m|=0x80000000u;
   if(i%4==1)j.a=UINT64_MAX-(random32()%1024);
   if(i%4==2)j.b=j.a+(random32()%1024);
   job(j);
  }
  reset();
  for(unsigned i=0;i<1000000;++i){
   uint32_t x=random32();d.valid_i=x&1;d.write_i=(x>>1)&1;d.wstrb_i=(x>>2)&15;
   d.addr_i=((x>>6)%28)*4+((i%31==0)?1:0);
   d.wdata_i=i%3?random32():(x>>13)%4;
   d.isolate_i=(x>>17)&1;d.stage_advance_i=(x>>18)&1;
   d.job_done_i=(x>>19)&1;d.job_error_i=(x>>20)&1;d.fault_i=(x>>21)&1;
   d.reset_ack_i=(x>>22)&1;d.recovery_ack_i=(x>>23)&1;d.engine_error_i=(x>>24)%10;
   if(i%97==0){d.dma_addr_bits_i=random32()%128;d.ram_region_valid_i=random32()%8;
    for(unsigned z=0;z<3;++z)region(z,(uint64_t(random32())<<32)|random32(),(uint64_t(random32())<<32)|random32());}
   d.rst_ni=i%257!=0;tick();
  }
  std::cout<<"{\"status\":\"PASS\",\"cycle_checks\":"<<cycles<<",\"directed_jobs\":"<<jobs
    <<",\"accepted_jobs\":"<<accepted<<",\"rejected_jobs\":"<<rejected
    <<",\"exhaustive_tile_chunk_triples\":"<<bucket_cases
    <<",\"random_cycles\":1000000,\"seed\":1129534001,\"assertions_enabled\":true}"<<std::endl;
  d.final();return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL at cycle "<<cycles<<": "<<e.what()<<std::endl;return 1;}
}
