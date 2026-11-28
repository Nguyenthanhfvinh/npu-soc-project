#include "Vnpu_cheshire_soc.h"
#include "verilated.h"
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
static void require(bool ok,const char*msg){if(!ok)throw std::runtime_error(msg);}
int main(int argc,char**argv){try{
 require(argc==5,"usage: simulator firmware.bin maps.txt result.json hang");
 auto ctx=std::make_unique<VerilatedContext>();ctx->threads(1);ctx->assertOn(true);
 auto d=std::make_unique<Vnpu_cheshire_soc>(ctx.get());
 std::vector<uint8_t> mem(0x800000,0xcd);
 auto load=[&](uint64_t address,const std::string&path){std::ifstream f(path,std::ios::binary);require(bool(f),"missing input binary");std::vector<char>x((std::istreambuf_iterator<char>(f)),{});require(address>=0x80000000 && address+x.size()<=0x80800000,"input mapping outside DDR");std::memcpy(mem.data()+address-0x80000000,x.data(),x.size());};
 load(0x80000000,argv[1]);std::ifstream setup(argv[2]);std::string line;
 while(std::getline(setup,line)){std::istringstream row(line);uint64_t a;std::string p;row>>std::hex>>a>>p;require(bool(row),"bad mapping");load(a,p);}
 auto word=[&](uint64_t a){uint64_t x=0;if(a>=0x80000000 && a+8<=0x80800000)std::memcpy(&x,mem.data()+a-0x80000000,8);return x;};
 uint64_t cycles=0,instructions=0,fences=0,wfi=0,mret=0,sleep=0,meip=0,npuwrites=0,writebytes=0,ackcycles=0,readbeats=0,npu_reads=0,writebeats=0;
 uint64_t code=0,lastpc=0;unsigned hang=unsigned(std::stoul(argv[4]));
 d->rst_ni=0;d->clk_i=0;d->hang_i=hang;d->mem_ready_i=1;d->replay_epoch_i=0;
 // Evaluate actual scheduled events and input/clock changes only. Advancing
 // time without an event does not require another combinational fixed point.
 auto advance=[&](uint64_t delta){auto end=ctx->time()+delta;while(d->eventsPending() && d->nextTimeSlot()<=end){ctx->time(d->nextTimeSlot());d->eval();}ctx->time(end);};
 for(;cycles<10000000;cycles++){
  d->clk_i=0;d->stale_replay_i=d->reset_count_o!=0;
  d->mem_rdata_i=word(d->mem_raddr_o);d->eval();
  auto next_data=word(d->mem_raddr_o);if(next_data!=d->mem_rdata_i){d->mem_rdata_i=next_data;d->eval();}
  if(cycles==10)d->rst_ni=1;
  if(d->rst_ni){
   for(unsigned port=0;port<2;port++)if(d->commit_valid_o&(1u<<port)){
    ++instructions;auto insn=port?d->commit_insn1_o:d->commit_insn0_o;lastpc=port?d->commit_pc1_o:d->commit_pc0_o;
    if(insn==0x0ff0000f)++fences;if(insn==0x10500073)++wfi;if(insn==0x30200073)++mret;
   }
   sleep+=bool(d->cpu_sleep_o);meip+=bool(d->cpu_meip_o);ackcycles+=bool(d->isolation_ack_o);
   if(d->ddr_read_fire_o){++readbeats;if(d->ddr_read_id_o==8)++npu_reads;}
   if(d->mem_valid_o && d->mem_ready_i){
    uint64_t a=d->mem_addr_o&~UINT64_C(7),v=d->mem_data_o;require(a>=0x80000000 && a+8<=0x80800000,"physical DDR write outside memory");
    if(d->mem_id_o==8){require(!d->isolation_ack_o,"NPU physical write during ACK");require(d->mem_epoch_o==d->domain_epoch_o,"retired NPU epoch wrote DDR");require(a>=0x80400000,"NPU modified cached code");++npuwrites;}
    ++writebeats;for(unsigned b=0;b<8;b++)if(d->mem_strb_o&(1u<<b)){mem[a-0x80000000+b]=uint8_t(v>>(8*b));++writebytes;}
   }
  }
  advance(5000);d->clk_i=1;d->eval();advance(5000);d->clk_i=0;
  code=word(0x807ff000);if((code&0xffff0000)==0x600d0000 || (code&0xfff00000)==0xbad00000)break;
  if(cycles==10000 || cycles==100000 || cycles==1000000)std::cerr<<"progress cycles="<<cycles<<" pc="<<std::hex<<lastpc<<" read="<<d->mem_raddr_o<<" data="<<d->mem_rdata_i<<" status="<<d->npu_status_o<<std::dec<<" instructions="<<instructions<<" writes="<<writebytes<<"\n";
 }
 require(code==0x600d0000,(std::string("RV64 firmware failed/watchdog; signature=")+std::to_string(code)+" pc="+std::to_string(lastpc)).c_str());
 require(instructions>0 && fences>0,"CPU instruction/fence execution missing");
 std::ofstream out(argv[3]);out<<"{\"status\":\"PASS\",\"cycles\":"<<cycles<<",\"retired_instructions\":"<<instructions<<",\"fence_instructions\":"<<fences<<",\"wfi_instructions\":"<<wfi<<",\"mret_instructions\":"<<mret<<",\"cpu_sleep_cycles\":"<<sleep<<",\"meip_cycles\":"<<meip<<",\"isr_claims\":"<<word(0x807ff010)<<",\"isr_completes\":"<<word(0x807ff018)<<",\"tensor_comparisons\":"<<word(0x807ff008)<<",\"prediction\":"<<word(0x807ff020)<<",\"npu_write_beats\":"<<npuwrites<<",\"ddr_written_bytes\":"<<writebytes<<",\"isolation_ack_cycles\":"<<ackcycles<<",\"target_resets\":"<<d->reset_count_o<<",\"cancelled_beats\":"<<d->cancelled_beats_o<<",\"dropped_replays\":"<<d->dropped_replays_o<<",\"actual_cva6\":true,\"actual_cheshire\":true,\"assertions_enabled\":true}";
 out.close();
 // Append bandwidth counters to the same JSON without changing DUT timing.
 {std::ifstream f(argv[3]);std::string s((std::istreambuf_iterator<char>(f)),{});s.pop_back();std::ofstream q(argv[3]);q<<s<<",\"ddr_read_beats\":"<<readbeats<<",\"ddr_write_beats\":"<<writebeats<<",\"npu_read_beats\":"<<npu_reads<<",\"clock_hz\":100000000,\"aggregate_bus_MB_s\":"<<(double(readbeats+writebeats)*8*100.0/double(cycles))<<"}";}
 std::ofstream image(std::string(argv[3])+".C.bin",std::ios::binary);image.write(reinterpret_cast<const char*>(mem.data()+0x7c0000),0x10000);
 d->final();return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 1;}}
