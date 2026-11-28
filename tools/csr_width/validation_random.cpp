// Additional validation-only coverage. Reuse the original old/new RTL miter,
// its public-output comparison and independent uint128 boundary oracle.
#define main original_csr_width_main
#include "lockstep.cpp"
#undef main
#include <sstream>

static std::array<uint64_t,10> errors{};
static uint64_t next64(uint64_t& state){
 uint64_t x=(state+=0x9e3779b97f4a7c15ull);
 x=(x^(x>>30))*0xbf58476d1ce4e5b9ull;
 x=(x^(x>>27))*0x94d049bb133111ebull;
 return x^(x>>31);
}
static uint64_t& base(Job& j,unsigned which){return which==0?j.a:which==1?j.b:j.c;}
static void check_job(const Job& j){uint32_t count;unsigned code=oracle(j,count);need(code<errors.size(),"Oracle code range");++errors[code];start(j);}
static void check_reset(const Job& j){reset();check_job(j);}
static void exact_regions(const Job& j){
 uint64_t t=((uint64_t(j.m)+7)/8)*((uint64_t(j.n)+7)/8),q=(uint64_t(j.k)+63)/64;
 d.ram_region_valid_i=7;
 region(0,j.a,j.a+t*q*512-1);region(1,j.b,j.b+t*q*512-1);region(2,j.c,j.c+t*256-1);
}
static std::string histogram(const std::array<uint64_t,10>& counts){
 std::ostringstream s;s<<"{";for(unsigned i=0;i<counts.size();++i){if(i)s<<",";s<<"\""<<i<<"\":"<<counts[i];}s<<"}";return s.str();
}
int main(int argc,char** argv){
 Verilated::commandArgs(argc,argv);
 try{
  const Job small{1,1,1,0x1000,0x2000,0x3000};
  const std::array<Job,5> shapes{{small,{9,9,65,0x100000000ull,0x200000000ull,0x300000000ull},
   {1024,256,1,0x100000000ull,0x200000000ull,0x300000000ull},
   {1,1,4096,0x100000000ull,0x200000000ull,0x300000000ull},
   {128,256,2688,0x100000000ull,0x200000000ull,0x300000000ull}}};
  // All three buffers: aligned and each possible low-three-bit violation.
  for(auto shape:shapes)for(unsigned which=0;which<3;++which)for(unsigned low=0;low<8;++low){
   Job j=shape;base(j,which)+=low;check_reset(j);
  }
  // Every address width, including uint64 carry-out at width 64.
  for(unsigned width=1;width<=64;++width){
   reset();d.dma_addr_bits_i=width;check_job({1,1,1,0,512,1024});
   if(width<11)continue;
   for(unsigned which=0;which<3;++which)for(unsigned delta=0;delta<2;++delta){
    Job j{1,1,1,0,512,1024};uint64_t len=which==2?256:512;
    uint64_t last=width==64?UINT64_MAX:((1ull<<width)-1);
    base(j,which)=last-(len-1)+8*delta;
    reset();d.dma_addr_bits_i=width;check_job(j);
   }
  }
  for(unsigned width:{0u,65u,127u}){reset();d.dma_addr_bits_i=width;check_job(small);}
  // Inclusive allowlist bounds, each region-valid bit, and reversed regions.
  for(unsigned mask=0;mask<8;++mask){reset();exact_regions(small);d.ram_region_valid_i=mask;check_job(small);}
  for(unsigned which=0;which<3;++which)for(unsigned mode=0;mode<5;++mode){
   reset();exact_regions(small);uint64_t first=which==0?small.a:which==1?small.b:small.c;
   uint64_t last=first+(which==2?256:512)-1;
   if(mode==0)first+=8;if(mode==1)last-=1;if(mode==2)first-=8;if(mode==3)last+=8;
   if(mode==4)first=last+1;region(which,first,last);check_job(small);
  }
  for(unsigned left=0;left<3;++left)for(unsigned right=0;right<3;++right)if(left!=right)
   for(int delta:{-8,0,8}){Job j=small;base(j,right)=base(j,left)+(left==2?256:512)+delta;check_reset(j);}
  // Competing faults must preserve the original error precedence.
  for(unsigned which=0;which<3;++which){
   Job j=small;base(j,which)=UINT64_MAX;check_reset(j); // alignment before overflow
   j=small;base(j,which)=UINT64_MAX-7;check_reset(j); // aligned overflow
   j=small;j.m=0;base(j,which)=UINT64_MAX;reset();d.ram_region_valid_i=0;check_job(j);
  }
  const uint64_t directed=jobs;
  const std::array<uint64_t,4> seeds{{0,1,0x43535232ull,0x9e3779b97f4a7c15ull}};
  std::ostringstream seed_results;
  for(unsigned si=0;si<seeds.size();++si){
   uint64_t state=seeds[si],a0=accepted,r0=rejected;auto e0=errors;
   for(unsigned i=0;i<10000;++i){
    unsigned kind=unsigned(next64(state)%12),which=unsigned(next64(state)%3);
    Job j{uint32_t(1+next64(state)%1024),uint32_t(1+next64(state)%256),uint32_t(1+next64(state)%4096),
          0x100000000ull,0x200000000ull,0x300000000ull};
    if(kind>=3){j.m=uint32_t(1+next64(state)%32);j.n=uint32_t(1+next64(state)%32);j.k=uint32_t(1+next64(state)%256);}
    reset();
    if(kind==3){if(which==0)j.m|=0x80000000u;else if(which==1)j.n|=0x80000000u;else j.k|=0x80000000u;}
    if(kind==4)base(j,which)+=1+next64(state)%7;
    if(kind==5)base(j,which)=(UINT64_MAX&~7ull)-8*(next64(state)%512);
    if(kind==6)base(j,(which+1)%3)=base(j,which)+8*(next64(state)%32);
    if(kind==7)d.dma_addr_bits_i=next64(state)%128;
    if(kind==8){exact_regions(j);d.ram_region_valid_i=next64(state)%8;
     if(next64(state)&1){unsigned z=which;d.ram_first_i[2*z]+=8;}}
    if(kind==9)for(unsigned z=0;z<3;++z)base(j,z)=next64(state)&~7ull;
    if(kind==10){j.m=uint32_t(next64(state));j.n=uint32_t(next64(state));j.k=uint32_t(next64(state));}
    if(kind==11){j.a|=1;j.b=j.a;d.ram_region_valid_i=0;d.dma_addr_bits_i=0;if(next64(state)&1)j.k=4097;}
    check_job(j);
   }
   std::array<uint64_t,10> eh{};for(unsigned e=0;e<eh.size();++e)eh[e]=errors[e]-e0[e];
   for(unsigned e:{0u,1u,2u,3u,4u,9u})need(eh[e]>0,"Seed missed a validation outcome");
   if(si)seed_results<<",";
   seed_results<<"{\"seed\":"<<seeds[si]<<",\"jobs\":10000,\"accepted\":"<<accepted-a0
    <<",\"rejected\":"<<rejected-r0<<",\"expected_error_counts\":"<<histogram(eh)<<"}";
  }
  std::cout<<"{\"status\":\"PASS\",\"directed_jobs\":"<<directed<<",\"random_jobs\":40000,\"total_jobs\":"<<jobs
   <<",\"accepted_jobs\":"<<accepted<<",\"rejected_jobs\":"<<rejected<<",\"cycle_checks\":"<<cycles
   <<",\"seeds\":["<<seed_results.str()<<"],\"expected_error_counts\":"<<histogram(errors)
   <<",\"assertions_enabled\":true}"<<std::endl;
  d.final();return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL at cycle "<<cycles<<": "<<e.what()<<std::endl;return 1;}
}
