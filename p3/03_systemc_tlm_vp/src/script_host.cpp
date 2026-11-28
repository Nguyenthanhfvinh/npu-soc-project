#include "platform.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>

using namespace npu;
namespace fs = std::filesystem;
static uint64_t number(const std::string& text) {
    require(!text.empty() && text[0]!='-',"unsigned integer required");
    size_t used=0; auto value=std::stoull(text,&used,0);
    require(used==text.size(),"invalid integer: "+text); return value;
}
static std::vector<unsigned char> read_file(const std::string& name) {
    std::ifstream stream(name,std::ios::binary); require(bool(stream),"cannot read "+name);
    return {std::istreambuf_iterator<char>(stream),{}};
}
static void write_file(const std::string& name, const std::vector<unsigned char>& bytes) {
    std::ofstream stream(name,std::ios::binary); require(bool(stream),"cannot write "+name);
    stream.write(reinterpret_cast<const char*>(bytes.data()),static_cast<std::streamsize>(bytes.size()));
    require(bool(stream),"failed output write");
}
struct Observation { bool write; uint64_t address, time; uint32_t data; int response; bool irq; };
struct Checkpoint { std::string label; uint64_t cycle, accepted, bursts; uint32_t status, pending, mask, error, index, count, jobs, rejection; bool offered, owned, irq; };

struct Host : sc_core::sc_module {
    tlm_utils::simple_initiator_socket<Host> bus{"bus"};
    tlm_utils::simple_initiator_socket<Host> probe{"probe"};
    Npu& npu; Memory& memory; sc_core::sc_signal<bool>& irq;
    std::vector<std::string> script;
    std::vector<Observation> observations;
    std::vector<Checkpoint> checkpoints;
    std::vector<int> memory_probes;
    std::string failure;
    SC_HAS_PROCESS(Host);
    Host(sc_core::sc_module_name name,Npu& dut,Memory& ram,sc_core::sc_signal<bool>& signal,
         const std::vector<std::string>& commands) : sc_module(name),npu(dut),memory(ram),irq(signal),script(commands) {
        SC_THREAD(run); SC_THREAD(watchdog);
    }
    void watchdog() {
        wait(sc_core::sc_time(100,sc_core::SC_MS));
        failure="global simulation watchdog: no liveness assumption granted"; sc_core::sc_stop();
    }
    uint32_t transaction(bool write,uint64_t addr,uint32_t value=0,unsigned strobe=15,
                         bool record=true,unsigned len=4,unsigned width=4,int command=-1,
                         unsigned annotation=0,bool null_data=false) {
        std::array<unsigned char,32> data{};
        std::array<unsigned char,4> enables{};
        put32(data.data(),value);
        for (unsigned i=0;i<4;++i) enables[i]=(strobe&(1U<<i)) ? TLM_BYTE_ENABLED : TLM_BYTE_DISABLED;
        tlm::tlm_generic_payload tx;
        tx.set_command(command<0 ? (write ? tlm::TLM_WRITE_COMMAND : tlm::TLM_READ_COMMAND) : static_cast<tlm::tlm_command>(command));
        tx.set_address(addr); tx.set_data_ptr(null_data ? nullptr : data.data());
        tx.set_data_length(len); tx.set_streaming_width(width);
        tx.set_byte_enable_ptr(enables.data()); tx.set_byte_enable_length(4);
        sc_core::sc_time delay=period*annotation; bus->b_transport(tx,delay);
        require(delay==sc_core::SC_ZERO_TIME && !tx.is_dmi_allowed(),"CSR target delay/DMI contract");
        const auto result=get32(data.data());
        if (record) observations.push_back({write,addr,sc_core::sc_time_stamp().value(),result,
                                            static_cast<int>(tx.get_response_status()),irq.read()});
        return result;
    }
    void wait_status(uint32_t mask,unsigned limit) {
        for (unsigned i=0;i<limit;++i) {
            if (transaction(false,npu.csr_base+NPU_REG_STATUS,0,15,false)&mask) return;
        }
        throw std::runtime_error("STATUS poll timed out; ownership not released");
    }
    void checkpoint(const std::string& label) {
        checkpoints.push_back({label,npu.cycles,npu.accepted.size(),memory.bursts.size(),npu.status(),npu.irq_status,
          npu.irq_enable,npu.error_code,npu.action_index,npu.action_count,npu.job_count,npu.rejection,
          npu.offered,npu.owned,irq.read()});
    }
    void run() {
        try {
            for (const auto& line : script) {
                std::istringstream input(line); std::string op; input>>op;
                if (op.empty() || op[0]=='#') continue;
                std::vector<std::string> args; std::string a; while (input>>a) args.push_back(a);
                auto u=[&](size_t i) { return number(args.at(i)); };
                if (op=="ALLOW") { require(npu.phase==Phase::Idle && u(0)<=u(1),"invalid allowlist setup"); npu.regions.push_back({u(0),u(1)}); }
                else if (op=="CSR_BASE") { require(npu.phase==Phase::Idle && u(0)%256==0 && u(0)<=UINT64_MAX-255,"invalid CSR base"); npu.csr_base=u(0); }
                else if (op=="DMA_BITS") { require(npu.phase==Phase::Idle && u(0)>0 && u(0)<=64,"invalid DMA width"); npu.dma_bits=static_cast<unsigned>(u(0)); }
                else if (op=="MAP") {
                    require(npu.phase==Phase::Idle && !npu.owned && !npu.offered,"MAP is idle harness initialization only");
                    memory.map(args.at(0),u(1),read_file(args.at(3)),u(2)!=0);
                }
                else if (op=="DUMP") write_file(args.at(1),memory.image(args.at(0)).bytes);
                else if (op=="READY") npu.stage_ready=u(0)!=0;
                else if (op=="CE") npu.compute_ce=u(0)!=0;
                else if (op=="FABRIC") { npu.fabric_isolated=u(0)!=0;npu.domain_reset_done=u(1)!=0;npu.old_responses_blocked=u(2)!=0; }
                else if (op=="CE_PERIOD") npu.ce_hold_period=static_cast<unsigned>(u(0));
                else if (op=="LATENCY") memory.extra_cycles=static_cast<unsigned>(u(0));
                else if (op=="STALL_PERIOD") { memory.stall_period=static_cast<unsigned>(u(0)); memory.periodic_cycles=static_cast<unsigned>(u(1)); }
                else if (op=="FAULT") { memory.fault_index=static_cast<int64_t>(u(0)); memory.fault_code=static_cast<unsigned>(u(1)); memory.unsafe_fault=u(2)!=0; }
                else if (op=="TICKS") for (uint64_t i=0;i<u(0);++i) wait(npu.tick);
                else if (op=="POLL") wait_status(static_cast<uint32_t>(u(0)),static_cast<unsigned>(u(1)));
                else if (op=="WAIT_ACCEPT" || op=="WAIT_OFFER") {
                    unsigned budget=2000000;
                    while (!(npu.current.kind==u(0) && (op=="WAIT_ACCEPT" ? npu.owned : npu.offered))) {
                        require(budget-->0,"stage wait timeout"); wait(npu.tick);
                    }
                }
                else if (op=="WAIT_COMPLETE") {
                    do { wait(npu.completion_ready); } while (npu.current.kind!=u(0));
                }
                else if (op=="WAIT_BURST") {
                    while (memory.bursts.size()<u(0)) wait(memory.issued);
                }
                else if (op=="CHECKPOINT") checkpoint(args.at(0));
                else if (op=="WRITE" || op=="WRITE_ABS") transaction(true,(op=="WRITE" ? npu.csr_base : 0)+u(0),static_cast<uint32_t>(u(1)),static_cast<unsigned>(u(2)));
                else if (op=="READ" || op=="READ_ABS") transaction(false,(op=="READ" ? npu.csr_base : 0)+u(0));
                else if (op=="RAW") transaction(u(0)==1,u(1),static_cast<uint32_t>(u(2)),static_cast<unsigned>(u(3)),true,
                    static_cast<unsigned>(u(4)),static_cast<unsigned>(u(5)),static_cast<int>(u(0)),static_cast<unsigned>(u(6)),u(7)!=0);
                else if (op=="MEM_PROBE") {
                    std::array<unsigned char,256> data{}; tlm::tlm_generic_payload tx;
                    tx.set_command(u(0) ? tlm::TLM_WRITE_COMMAND : tlm::TLM_READ_COMMAND);
                    tx.set_address(u(1)); tx.set_data_ptr(data.data()); tx.set_data_length(static_cast<unsigned>(u(2))); tx.set_streaming_width(static_cast<unsigned>(u(3)));
                    sc_core::sc_time delay=sc_core::SC_ZERO_TIME; probe->b_transport(tx,delay);
                    memory_probes.push_back(static_cast<int>(tx.get_response_status()));
                }
                else throw std::runtime_error("unknown script operation: "+op);
            }
            checkpoint("final");
        } catch (const std::exception& e) { failure=e.what(); }
        sc_core::sc_stop();
    }
};

static void trace(const std::string& path,const Host& host,const Npu& n,const Memory& memory) {
    std::ofstream out(path); require(bool(out),"cannot write trace");
    out << "{\"systemc\":\"" << sc_core::sc_version() << "\",\"time_resolution_ps\":1,\"period_ps\":10000,\"cycles\":" << n.cycles
        << ",\"internal_cycles\":" << n.internal_cycles << ",\"compute_stalls\":" << n.compute_stalls
        << ",\"dma_cycles\":" << n.dma_cycles << ",\"macs\":" << n.useful_macs << ",\"clears\":" << n.accumulator_clears
        << ",\"job_start_cycle\":" << n.job_start_cycle << ",\"terminal_cycle\":" << n.terminal_cycle
        << ",\"bus_transactions\":" << n.bus_transactions << ",\"actions\":[";
    bool first=true;
    for (const auto& a : n.accepted) {
        if (!first) out<<',';
        first=false;
        out<<"{\"index\":"<<a.index<<",\"kind\":"<<a.kind<<",\"tile\":"<<a.tile<<",\"chunk\":"<<a.chunk
           <<",\"addr\":\""<<hex64(a.addr)<<"\",\"byte_count\":"<<a.bytes<<",\"m_valid\":"<<a.rows<<",\"n_valid\":"<<a.cols
           <<",\"k_valid\":"<<a.valid_k<<",\"clear_acc\":"<<(a.clear ? "true":"false")<<",\"last_k\":"<<(a.last_k ? "true":"false")
           <<",\"job_id\":"<<a.job_id<<",\"token\":"<<a.token<<'}';
    }
    out<<"],\"bursts\":["; first=true;
    for (const auto& b : memory.bursts) {
        if (!first) out<<',';
        first=false;
        out<<"{\"addr\":\""<<hex64(b.addr)<<"\",\"beats\":"<<b.beats<<",\"write\":"<<(b.write?"true":"false")
           <<",\"success\":"<<(b.success?"true":"false")<<",\"quiesced\":"<<(b.quiesced?"true":"false")<<",\"response\":"<<b.response
           <<",\"begin_ps\":"<<b.begin_ps<<",\"end_ps\":"<<b.end_ps<<'}';
    }
    out<<"],\"mmio\":["; first=true;
    for (const auto& b : host.observations) {
        if (!first) out<<',';
        first=false;
        out<<"{\"write\":"<<(b.write?"true":"false")<<",\"addr\":\""<<hex64(b.address)<<"\",\"data\":"<<b.data
           <<",\"response\":"<<b.response<<",\"time_ps\":"<<b.time<<",\"irq\":"<<(b.irq?"true":"false")<<'}';
    }
    out<<"],\"checkpoints\":["; first=true;
    for (const auto& c : host.checkpoints) {
        if (!first) out<<',';
        first=false;
        out<<"{\"label\":\""<<c.label<<"\",\"cycle\":"<<c.cycle<<",\"accepted\":"<<c.accepted<<",\"bursts\":"<<c.bursts
           <<",\"status\":"<<c.status<<",\"irq_status\":"<<c.pending<<",\"irq_enable\":"<<c.mask<<",\"error\":"<<c.error
           <<",\"index\":"<<c.index<<",\"count\":"<<c.count<<",\"jobs\":"<<c.jobs<<",\"rejection\":"<<c.rejection
           <<",\"offered\":"<<(c.offered?"true":"false")<<",\"owned\":"<<(c.owned?"true":"false")<<",\"irq\":"<<(c.irq?"true":"false")<<'}';
    }
    out<<"],\"memory_probes\":["; first=true;
    for (const auto response : host.memory_probes) { if (!first) out<<','; first=false; out<<response; }
    out<<"]}\n";
    require(bool(out),"trace write failed");
}

int sc_main(int argc,char* argv[]) {
    try {
        require(argc==3,"usage: npu_vp script.txt trace.json");
        require(sc_core::sc_get_time_resolution()==sc_core::sc_time(1,sc_core::SC_PS),"VP requires 1 ps resolution");
        std::ifstream file(argv[1]); require(bool(file),"missing script");
        std::vector<std::string> commands; std::string line;
        while (std::getline(file,line)) commands.push_back(line);
        Memory memory("ram"); Npu npu("npu"); sc_core::sc_signal<bool> irq("irq");
        Host host("host",npu,memory,irq,commands);
        npu.irq(irq); host.bus.bind(npu.csr); npu.dma.bind(memory.socket);
        // A second real initiator is used only for malformed memory-payload tests.
        // Its target shares the same RAM via a forwarding target below.
        struct ProbeTarget : sc_core::sc_module {
            tlm_utils::simple_target_socket<ProbeTarget> socket{"socket"}; Memory& mem;
            ProbeTarget(sc_core::sc_module_name name,Memory& m) : sc_module(name),mem(m) {
                socket.register_b_transport(this,&ProbeTarget::transport);
            }
            void transport(tlm::tlm_generic_payload& tx,sc_core::sc_time& delay) { mem.transport(tx,delay); }
        } probe_target("probe_target",memory);
        host.probe.bind(probe_target.socket);
        sc_core::sc_start();
        trace(argv[2],host,npu,memory);
        if (!host.failure.empty()) { std::cerr<<host.failure<<'\n'; return 1; }
        return 0;
    } catch (const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
