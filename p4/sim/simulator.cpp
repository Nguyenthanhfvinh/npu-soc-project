#include "Vnpu_top.h"
#include "verilated.h"
#include "verilated_cov.h"
#include <array>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
static void need(bool ok,const std::string& msg){if(!ok)throw std::runtime_error(msg);}
static uint64_t num(const std::string& s){size_t n;need(!s.empty()&&s[0]!='-',"unsigned argument");auto x=std::stoull(s,&n,0);need(n==s.size(),"bad number");return x;}
static std::string hex(uint64_t x){std::ostringstream o;o<<"0x"<<std::hex<<std::setw(16)<<std::setfill('0')<<x;return o.str();}
struct Image {std::string name;uint64_t base;bool write;std::vector<uint8_t> data;};
struct Action {unsigned kind,index,tile,chunk,bytes,m,n,k,job;uint64_t addr;bool clear,last;};
struct Burst {uint64_t addr,cycle;unsigned beats;bool write;};
struct Bus {uint64_t addr,cycle;uint32_t data;bool write,error;};
struct Check {std::string name;uint64_t cycle;unsigned status,error,irq,mask,index,count,reject;bool owner,offer,iso,ack;size_t actions,bursts;};
struct WBeat {uint64_t data;uint8_t strb;bool last;};
struct Sim {
 std::unique_ptr<VerilatedContext> ctx{new VerilatedContext};Vnpu_top d{ctx.get()};
 uint64_t cycle=0;std::vector<Image> images;std::vector<Action> actions;std::vector<Burst> bursts;std::vector<Bus> bus;std::vector<Check> checks;
 bool reading=false,rpresent=false,awhave=false,bpresent=false,seen_wvalid=false;uint64_t ra=0,wa=0,rword=0;
 unsigned rn=0,rpos=0,wn=0,rdelay=0,bdelay=0,rresponse=0,bresponse=0;bool rlast=false;
 std::vector<WBeat> wqueue;size_t wapplied=0,readordinal=0,writeordinal=0;
 int64_t fault=-1;unsigned faultresp=2,faultbeat=0;std::string faultmode="response";
 unsigned random_period=0,aw_order=0,region=0,ce_period=0;bool saved_ce=true;
 bool ar_gate=true,aw_gate=true,w_gate=true,r_gate=true,b_gate=true;
 bool held_ar=false,held_aw=false,held_w=false;uint64_t ar_addr=0,aw_addr=0,w_data=0;unsigned ar_len=0,aw_len=0,w_last=0;
 Sim(){
  d.rst_ni=0;d.clk_i=0;d.external_fault_i=0;d.csr_valid_i=0;d.stage_ready_i=1;d.compute_ce_i=1;d.dma_addr_bits_i=64;d.ram_region_valid_i=0;
  d.fabric_isolated_i=0;d.domain_reset_done_i=0;d.old_responses_blocked_i=0;
  for(unsigned i=0;i<6;++i){d.ram_first_i[i]=0;d.ram_last_i[i]=0;}
  for(int i=0;i<4;i++)tick();d.rst_ni=1;tick();
 }
 uint64_t readword(uint64_t addr,bool &ok){
  for(auto &x:images)if(addr>=x.base && x.data.size()>=8 && addr-x.base<=x.data.size()-8){
   uint64_t v=0;for(unsigned i=0;i<8;++i)v|=uint64_t(x.data[addr-x.base+i])<<(8*i);return v;
  }ok=false;return 0;
 }
 void writeword(uint64_t addr,const WBeat& w){
  for(auto &x:images)if(addr>=x.base&&x.data.size()>=8&&addr-x.base<=x.data.size()-8){
   need(x.write,"DUT wrote readonly input");for(unsigned i=0;i<8;i++)if(w.strb&(1u<<i))x.data[addr-x.base+i]=uint8_t(w.data>>(8*i));return;
  }throw std::runtime_error("DUT write outside mapped memory");
 }
 bool allowed(unsigned lane){return !random_period || (cycle+lane)%random_period!=0;}
 void drive(){
  if(d.domain_reset_done_i && d.fabric_isolated_i && d.old_responses_blocked_i){reading=false;rpresent=false;awhave=false;bpresent=false;wqueue.clear();wapplied=0;}
  bool blocked=d.fabric_isolated_i;
  d.arready_i=ar_gate && !reading && !blocked && allowed(1);
  d.awready_i=aw_gate && !awhave && !blocked && allowed(2) && (aw_order==1?(seen_wvalid||d.wvalid_o):aw_order==2?wqueue.size()>=unsigned(d.awlen_o)+1:true);
  d.wready_i=w_gate && !blocked && wqueue.size()<16 && allowed(3) && (aw_order!=3 || awhave);
  if(!rpresent && r_gate && reading && rdelay==0 && allowed(4) && !blocked){
   bool ok=true;rword=readword(ra+uint64_t(rpos)*8,ok);rresponse=ok?0:3;rlast=rpos+1==rn;
   if(int64_t(readordinal)==fault){
    if(faultmode=="response" && rpos==faultbeat)rresponse=faultresp;
    if(faultmode=="missing" && rpos+1==rn)rlast=false;
    if(faultmode=="early" && rpos==0)rlast=true;
   }rpresent=true;
  }
  if(b_gate&&awhave&&wqueue.size()==wn&&!bpresent&&bdelay==0&&allowed(5)&&!blocked){bpresent=true;bresponse=int64_t(writeordinal)==fault?faultresp:0;}
  d.rvalid_i=rpresent && !blocked;d.rdata_i=rword;d.rlast_i=rlast;d.rresp_i=rresponse;d.rid_i=0;
  d.bvalid_i=bpresent && !blocked;d.bresp_i=bresponse;d.bid_i=0;
  d.compute_ce_i=saved_ce && (!ce_period || cycle%ce_period!=0);
 }
 void geometry(uint64_t addr,unsigned len,unsigned size,unsigned burst,unsigned id){
  need((addr&7)==0 && len<16 && size==3 && burst==1 && id==0,"AXI geometry/ID");
  need((addr&4095)+8*(len+1)<=4096 && uint64_t(8*(len+1)-1)<=~addr,"AXI page/overflow");
 }
 void tick(){
  d.clk_i=0;drive();d.eval();drive();d.eval(); // settle slave READY dependent on current VALID
  if(d.rst_ni){
   if(held_ar&&!d.isolation_ack_o)need(d.arvalid_o&&d.araddr_o==ar_addr&&d.arlen_o==ar_len,"AR changed under stall/reset");
   if(held_aw&&!d.isolation_ack_o)need(d.awvalid_o&&d.awaddr_o==aw_addr&&d.awlen_o==aw_len,"AW changed under stall/reset");
   if(held_w&&!d.isolation_ack_o)need(d.wvalid_o&&d.wdata_o==w_data&&d.wlast_o==w_last,"W changed under stall/reset");
   if(d.arvalid_o)geometry(d.araddr_o,d.arlen_o,d.arsize_o,d.arburst_o,d.arid_o);
   if(d.awvalid_o)geometry(d.awaddr_o,d.awlen_o,d.awsize_o,d.awburst_o,d.awid_o);
  }
  held_ar=d.arvalid_o&&!d.arready_i;held_aw=d.awvalid_o&&!d.awready_i;held_w=d.wvalid_o&&!d.wready_i;
  ar_addr=d.araddr_o;ar_len=d.arlen_o;aw_addr=d.awaddr_o;aw_len=d.awlen_o;w_data=d.wdata_o;w_last=d.wlast_o;
  bool ar=d.arvalid_o&&d.arready_i,aw=d.awvalid_o&&d.awready_i,w=d.wvalid_o&&d.wready_i,r=d.rvalid_i&&d.rready_o,b=d.bvalid_i&&d.bready_o;
  uint64_t araddr=d.araddr_o,awaddr=d.awaddr_o;unsigned arlen=d.arlen_o,awlen=d.awlen_o;WBeat wb{d.wdata_o,d.wstrb_o,bool(d.wlast_o)};
  if(d.mon_stage_accept_o)actions.push_back({d.mon_kind_o,d.mon_index_o,d.mon_tile_o,d.mon_chunk_o,d.mon_bytes_o,
    d.mon_rows_o,d.mon_cols_o,d.mon_valid_k_o,d.mon_job_id_o,d.mon_addr_o,bool(d.mon_clear_o),bool(d.mon_last_k_o)});
  ctx->timeInc(5);d.clk_i=1;d.eval();ctx->timeInc(5);d.clk_i=0;d.eval();++cycle;
  if(r){rpresent=false;++rpos;if(rpos>=rn || rlast)reading=false;}
  if(d.wvalid_o)seen_wvalid=true;
  if(b){bpresent=false;awhave=false;wqueue.clear();wapplied=0;seen_wvalid=false;}
  if(ar){need(!reading,"Multiple read bursts in flight");reading=true;ra=araddr;rn=arlen+1;rpos=0;rdelay=2;readordinal=bursts.size();bursts.push_back({ra,cycle,rn,false});}
  if(aw){need(!awhave,"Multiple AW outstanding");awhave=true;wa=awaddr;wn=awlen+1;writeordinal=bursts.size();bursts.push_back({wa,cycle,wn,true});}
  if(w){need(wb.strb==255,"non-full WSTRB");wqueue.push_back(wb);bdelay=2;}
  if(awhave){
   need(wqueue.size()<=wn,"Too many W beats");
   while(wapplied<wqueue.size()){
    need(wqueue[wapplied].last==(wapplied+1==wn),"bad WLAST");writeword(wa+wapplied*8,wqueue[wapplied]);++wapplied;
   }
  }
  if(rdelay)--rdelay;if(bdelay)--bdelay;
  need(cycle<10000000,"testbench watchdog; no recovery inferred from timeout");
 }
 uint32_t mmio(bool write,uint64_t addr,uint32_t value=0,unsigned strobe=15,bool record=true){
  d.csr_valid_i=1;d.csr_write_i=write;d.csr_addr_i=addr;d.csr_wdata_i=value;d.csr_wstrb_i=strobe;
  d.clk_i=0;drive();d.eval();uint32_t result=write?value:d.csr_rdata_o;bool error=d.csr_error_o;
  if(record)bus.push_back({addr,cycle,result,write,error});tick();d.csr_valid_i=0;d.eval();return result;
 }
 void check(const std::string &name){checks.push_back({name,cycle,d.mon_status_o,d.mon_error_o,d.mon_irqstatus_o,d.mon_irqmask_o,
  d.mon_csrindex_o,d.mon_actioncount_o,d.mon_reject_o,bool(d.mon_owner_o),bool(d.mon_stage_valid_o),bool(d.isolate_req_o),bool(d.isolation_ack_o),actions.size(),bursts.size()});}
 void execute(const std::string &path){
  std::ifstream input(path);need(bool(input),"script missing");std::string line;
  while(std::getline(input,line)){
   std::istringstream stream(line);std::string op,arg;stream>>op;if(op.empty()||op[0]=='#')continue;
   std::vector<std::string> a;while(stream>>arg)a.push_back(arg);auto u=[&](size_t i){return num(a.at(i));};
   if(op=="MAP"){
    std::ifstream f(a.at(3),std::ios::binary);need(bool(f),"image missing");
    Image x{a.at(0),u(1),bool(u(2)),{std::istreambuf_iterator<char>(f),{}}};
    need(!x.data.empty()&&x.data.size()-1<=~x.base,"invalid image");images.push_back(x);
   }else if(op=="ALLOW"){
    need(region<3&&u(0)<=u(1),"region setup");unsigned i=region++;
    d.ram_first_i[2*i]=uint32_t(u(0));d.ram_first_i[2*i+1]=uint32_t(u(0)>>32);
    d.ram_last_i[2*i]=uint32_t(u(1));d.ram_last_i[2*i+1]=uint32_t(u(1)>>32);d.ram_region_valid_i|=1u<<i;
   }else if(op=="DMA_BITS")d.dma_addr_bits_i=u(0);
   else if(op=="WRITE")mmio(true,u(0),uint32_t(u(1)),unsigned(u(2)));
   else if(op=="READ")mmio(false,u(0));
   else if(op=="TICKS")for(uint64_t i=0;i<u(0);i++)tick();
   else if(op=="READY")d.stage_ready_i=u(0);
   else if(op=="CE")saved_ce=u(0);
   else if(op=="STALL_PERIOD")random_period=u(0);
   else if(op=="CE_PERIOD")ce_period=u(0);
   else if(op=="AW_ORDER")aw_order=u(0);
   else if(op=="AR_READY")ar_gate=u(0);
   else if(op=="AW_READY")aw_gate=u(0);
   else if(op=="W_READY")w_gate=u(0);
   else if(op=="R_VALID")r_gate=u(0);
   else if(op=="B_VALID")b_gate=u(0);
   else if(op=="WAIT_SIGNAL"){
    unsigned limit=2000000;
    auto hit=[&](){return a.at(0)=="AR"?bool(d.arvalid_o):a.at(0)=="AW"?bool(d.awvalid_o):
       a.at(0)=="W"?bool(d.wvalid_o):a.at(0)=="R_PENDING"?reading:
       a.at(0)=="W_COMPLETE"?awhave&&wqueue.size()==wn:false;};
    while(!hit()){need(limit-->0,"signal wait timeout");tick();}
   }
   else if(op=="WAIT_RETIRE"){
    unsigned limit=2000000;while(!d.mon_job_done_o){need(limit-->0,"retirement wait");tick();}
   }
   else if(op=="FAULT"){fault=int64_t(u(0));faultresp=u(1);faultmode=a.at(2);faultbeat=a.size()>3?u(3):0;}
   else if(op=="FABRIC"){d.fabric_isolated_i=u(0);d.domain_reset_done_i=u(1);d.old_responses_blocked_i=u(2);}
   else if(op=="CHECKPOINT")check(a.at(0));
   else if(op=="WAIT_ACCEPT"){
    unsigned limit=2000000;while(!(d.mon_owner_o&&d.mon_kind_o==u(0))){need(limit-->0,"stage wait");tick();}
   }else if(op=="WAIT_BURST")while(bursts.size()<u(0))tick();
   else if(op=="POLL"){
    bool found=false;for(uint64_t i=0;i<u(1);i++)if(mmio(false,8,0,15,false)&u(0)){found=true;break;}need(found,"poll timed out; owner retained");
   }else if(op=="DUMP"){
    bool found=false;for(auto &x:images)if(x.name==a.at(0)){std::ofstream f(a.at(1),std::ios::binary);f.write(reinterpret_cast<const char*>(x.data.data()),x.data.size());need(bool(f),"dump failed");found=true;}need(found,"unknown dump");
   }else throw std::runtime_error("unknown op "+op);
  }check("final");
 }
 void trace(const std::string &path){
  std::ofstream out(path);need(bool(out),"trace missing");out<<"{\"dut\":\"Verilated npu_top RTL\",\"cycles\":"<<cycle<<",\"assertions_enabled\":true,\"actions\":[";bool first=true;
  for(auto &a:actions){if(!first)out<<',';first=false;out<<"{\"index\":"<<a.index<<",\"kind\":"<<a.kind<<",\"tile\":"<<a.tile<<",\"chunk\":"<<a.chunk<<",\"addr\":\""<<hex(a.addr)<<"\",\"byte_count\":"<<a.bytes<<",\"m_valid\":"<<a.m<<",\"n_valid\":"<<a.n<<",\"k_valid\":"<<a.k<<",\"job_id\":"<<a.job<<",\"clear_acc\":"<<(a.clear?"true":"false")<<",\"last_k\":"<<(a.last?"true":"false")<<'}';}
  out<<"],\"bursts\":[";first=true;
  for(auto &b:bursts){if(!first)out<<',';first=false;out<<"{\"addr\":\""<<hex(b.addr)<<"\",\"beats\":"<<b.beats<<",\"write\":"<<(b.write?"true":"false")<<",\"cycle\":"<<b.cycle<<'}';}
  out<<"],\"mmio\":[";first=true;
  for(auto &b:bus){if(!first)out<<',';first=false;out<<"{\"addr\":\""<<hex(b.addr)<<"\",\"data\":"<<b.data<<",\"write\":"<<(b.write?"true":"false")<<",\"error\":"<<(b.error?"true":"false")<<",\"cycle\":"<<b.cycle<<'}';}
  out<<"],\"checkpoints\":[";first=true;
  for(auto &c:checks){if(!first)out<<',';first=false;out<<"{\"label\":\""<<c.name<<"\",\"cycle\":"<<c.cycle<<",\"status\":"<<c.status<<",\"error\":"<<c.error<<",\"irq_status\":"<<c.irq<<",\"irq_mask\":"<<c.mask<<",\"index\":"<<c.index<<",\"count\":"<<c.count<<",\"rejection\":"<<c.reject<<",\"owner\":"<<(c.owner?"true":"false")<<",\"offered\":"<<(c.offer?"true":"false")<<",\"isolate_req\":"<<(c.iso?"true":"false")<<",\"isolation_ack\":"<<(c.ack?"true":"false")<<",\"actions\":"<<c.actions<<",\"bursts\":"<<c.bursts<<'}';}
  out<<"]}\n";
 }
};
int main(int argc,char** argv){
 try{need(argc==3,"npu_rtl script trace");Sim s;s.execute(argv[1]);s.trace(argv[2]);s.d.final();s.ctx->coveragep()->write((std::string(argv[2])+".coverage").c_str());return 0;}
 catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
}
