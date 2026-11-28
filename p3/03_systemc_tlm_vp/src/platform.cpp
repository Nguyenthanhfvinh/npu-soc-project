#include "platform.hpp"
#include <algorithm>
#include <iomanip>
#include <sstream>
#include <stdexcept>

namespace npu {
void require(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}
std::string hex64(uint64_t value) {
    std::ostringstream out;
    out << "0x" << std::hex << std::setw(16) << std::setfill('0') << value;
    return out.str();
}
uint32_t get32(const unsigned char* p) {
    return uint32_t(p[0]) | (uint32_t(p[1]) << 8) | (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24);
}
void put32(unsigned char* p, uint32_t v) {
    for (unsigned i=0; i<4; ++i) p[i] = static_cast<unsigned char>(v >> (8*i));
}
static bool fits(uint64_t base, uint64_t bytes) {
    return bytes > 0 && bytes-1 <= std::numeric_limits<uint64_t>::max()-base;
}
Memory::Memory(sc_core::sc_module_name name) : sc_module(name) {
    socket.register_b_transport(this, &Memory::transport);
}
void Memory::map(const std::string& name, uint64_t base, const std::vector<unsigned char>& bytes, bool writable) {
    require(fits(base, bytes.size()), "invalid memory image span");
    for (const auto& x : images) {
        require(x.name != name && (base > x.base+x.bytes.size()-1 || x.base > base+bytes.size()-1),
                "overlapping or duplicate memory image");
    }
    images.push_back({name, base, bytes, writable});
}
Image& Memory::image(const std::string& name) {
    for (auto& x : images) if (x.name == name) return x;
    throw std::runtime_error("unknown image: " + name);
}
void Memory::transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    tx.set_dmi_allowed(false);
    if (delay != sc_core::SC_ZERO_TIME) { wait(delay); delay = sc_core::SC_ZERO_TIME; }
    const auto addr = tx.get_address();
    const auto len = tx.get_data_length();
    const bool write = tx.is_write();
    Integrity* integrity = nullptr; tx.get_extension(integrity);
    if (integrity) integrity->quiesced = true;
    if (!tx.is_read() && !write) { tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE); return; }
    if (!tx.get_data_ptr() || len==0 || len>128 || len%8 || tx.get_streaming_width()!=len) {
        tx.set_response_status(tlm::TLM_BURST_ERROR_RESPONSE); return;
    }
    if (tx.get_byte_enable_ptr()) { tx.set_response_status(tlm::TLM_BYTE_ENABLE_ERROR_RESPONSE); return; }
    if (addr%8 || !fits(addr,len) || (addr & 4095)+len>4096) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE); return;
    }
    Image* target = nullptr;
    for (auto& x : images) if (addr>=x.base && len<=x.bytes.size() && addr-x.base<=x.bytes.size()-len) target=&x;
    const auto ordinal = bursts.size();
    const bool inject = fault_index>=0 && ordinal==static_cast<uint64_t>(fault_index);
    const bool success = target && (!write || target->writable) && !inject;
    const bool safe = !(inject && unsafe_fault);
    const auto begin = sc_core::sc_time_stamp().value();
    unsigned cost = len/8+1+extra_cycles;
    if (stall_period && ordinal%stall_period==0) cost += periodic_cycles;
    const auto response=success ? tlm::TLM_OK_RESPONSE :
        (inject && fault_code==1 ? tlm::TLM_GENERIC_ERROR_RESPONSE : tlm::TLM_ADDRESS_ERROR_RESPONSE);
    bursts.push_back({addr,begin,0,len/8,write,success,safe,static_cast<int>(response)});
    issued.notify(sc_core::SC_ZERO_TIME);
    wait(period*cost); // Includes all completion latency, including write response.
    if (success) {
        auto offset = static_cast<size_t>(addr-target->base);
        if (write) std::copy_n(tx.get_data_ptr(),len,target->bytes.begin()+offset);
        else std::copy_n(target->bytes.begin()+offset,len,tx.get_data_ptr());
    }
    bursts[ordinal].end_ps = sc_core::sc_time_stamp().value();
    if (integrity) integrity->quiesced = safe;
    tx.set_response_status(response);
}

Npu::Npu(sc_core::sc_module_name name) : sc_module(name) {
    csr.register_b_transport(this, &Npu::transport);
    SC_THREAD(clock_thread);
    SC_THREAD(worker);
}
uint32_t Npu::status() const {
    switch (phase) {
    case Phase::Idle: return NPU_STATUS_IDLE;
    case Phase::Done: return NPU_STATUS_DONE;
    case Phase::Error: return NPU_STATUS_ERROR;
    case Phase::Quiesce: case Phase::FaultHold: return NPU_STATUS_BUSY|NPU_STATUS_QUIESCE;
    default: return NPU_STATUS_BUSY;
    }
}
void Npu::clear_job() {
    action_index=action_count=0; snapshot={}; a_valid=b_valid=c_valid=false; computed_chunks=0;
}
void Npu::reset_clean() {
    require(!owned && !offered, "reset cannot discard an offer or owner");
    terminal_cycle=cycles;
    config.fill(0); phase=Phase::Idle; irq_enable=irq_status=error_code=rejection=job_count=0;
    clear_job(); acc.fill(0); abuf.fill(0); bbuf.fill(0); cbuf.fill(0);
}
uint32_t Npu::read_register(unsigned off) const {
    switch (off) {
    case NPU_REG_ID: return NPU_ID_RESET;
    case NPU_REG_CONTROL: return 0;
    case NPU_REG_STATUS: return status();
    case NPU_REG_IRQ_ENABLE: return irq_enable;
    case NPU_REG_IRQ_STATUS: return irq_status;
    case NPU_REG_ERROR_CODE: return error_code;
    case NPU_REG_REJECT_STATUS: return rejection;
    case NPU_REG_ABI_VERSION: return NPU_ABI_VERSION;
    case NPU_REG_ACTION_INDEX: return action_index;
    case NPU_REG_ACTION_COUNT: return action_count;
    case NPU_REG_JOB_COUNT: return job_count;
    case NPU_REG_CAPABILITIES: return NPU_CAPABILITIES_RESET;
    case NPU_REG_MAX_M: return NPU_LIMIT_M;
    case NPU_REG_MAX_N: return NPU_LIMIT_N;
    case NPU_REG_MAX_K: return NPU_LIMIT_K;
    case NPU_REG_MAX_ACTIONS: return NPU_LIMIT_ACTIONS;
    default: return config.at((off-NPU_REG_A_LO)/4);
    }
}
uint32_t Npu::validate(const Job& j) const {
    if (!j.m || j.m>NPU_LIMIT_M || !j.n || j.n>NPU_LIMIT_N || !j.k || j.k>NPU_LIMIT_K) return NPU_ERROR_BAD_DIM;
    uint64_t tiles=uint64_t((j.m+7)/8)*((j.n+7)/8), q=(j.k+63)/64;
    if (tiles*(3*q+2)>NPU_LIMIT_ACTIONS) return NPU_ERROR_BAD_DIM;
    std::array<uint64_t,3> base{j.a,j.b,j.c}, size{tiles*q*512,tiles*q*512,tiles*256};
    for (unsigned i=0;i<3;++i) {
        if (base[i]%8) return NPU_ERROR_BAD_ALIGN;
        if (!fits(base[i],size[i])) return NPU_ERROR_ADDRESS_OVERFLOW;
    }
    for (unsigned i=0;i<3;++i) for (unsigned z=i+1;z<3;++z)
        if (base[i]<=base[z]+size[z]-1 && base[z]<=base[i]+size[i]-1) return NPU_ERROR_ADDRESS_OVERLAP;
    for (unsigned i=0;i<3;++i) {
        const auto end = base[i]+size[i]-1;
        if (dma_bits<64 && end>=(uint64_t(1)<<dma_bits)) return NPU_ERROR_DMA_ADDRESS_RANGE;
        bool allowed=false;
        for (const auto& r : regions) if (r.first<=base[i] && end<=r.last) allowed=true;
        if (!allowed) return NPU_ERROR_DMA_ADDRESS_RANGE;
    }
    return 0;
}
void Npu::error(uint32_t code) { phase=Phase::Error; error_code=code; irq_status|=NPU_IRQ_STATUS_ERROR; terminal_cycle=cycles; }
void Npu::start() {
    if (phase!=Phase::Idle || isolate_req) { rejection|=NPU_REJECT_STATUS_BUSY_START; return; }
    Job j{config[6],config[7],config[8],uint64_t(config[0])|(uint64_t(config[1])<<32),
          uint64_t(config[2])|(uint64_t(config[3])<<32),uint64_t(config[4])|(uint64_t(config[5])<<32)};
    if (const auto err=validate(j)) { error(err); return; }
    snapshot=j; ++job_count; action_index=0; job_start_cycle=cycles; terminal_cycle=0;
    action_count=((j.m+7)/8)*((j.n+7)/8)*(3*((j.k+63)/64)+2);
    phase=Phase::Busy; a_valid=b_valid=c_valid=false; computed_chunks=0;
    launched.notify(sc_core::SC_ZERO_TIME);
}
bool Npu::write_register(unsigned off, uint32_t value) {
    if (off>=NPU_REG_A_LO && off<=NPU_REG_K) {
        if (phase!=Phase::Idle) return false;
        config[(off-NPU_REG_A_LO)/4]=value; return true;
    }
    if (off==NPU_REG_CONTROL) {
        if (value>2) return false;
        if (value==NPU_CONTROL_START) start();
        if (value==NPU_CONTROL_SOFT_RESET) {
            if (phase==Phase::FaultHold) return true; // No modeled physical recovery authority.
            if (phase==Phase::Busy || phase==Phase::Quiesce) phase=Phase::Quiesce;
            else reset_clean();
        }
        return true;
    }
    if (off==NPU_REG_IRQ_ENABLE) {
        if (value&~3U) return false;
        irq_enable=value; return true;
    }
    if (off==NPU_REG_REJECT_STATUS) {
        if (value&~1U) return false;
        rejection&=~value; return true;
    }
    if (off==NPU_REG_IRQ_STATUS) {
        if (value&~3U) return false;
        irq_status&=~value;
        if (phase==Phase::FaultHold) irq_status|=NPU_IRQ_STATUS_ERROR;
        if ((phase==Phase::Done && !(irq_status&1U)) || (phase==Phase::Error && !(irq_status&2U))) {
            phase=Phase::Idle; error_code=0; clear_job();
        }
        return true;
    }
    return false;
}
void Npu::mmio(tlm::tlm_generic_payload& tx) {
    const auto addr=tx.get_address();
    tx.set_dmi_allowed(false);
    if (!tx.is_read() && !tx.is_write()) { tx.set_response_status(tlm::TLM_COMMAND_ERROR_RESPONSE); return; }
    if (!tx.get_data_ptr() || tx.get_data_length()!=4 || tx.get_streaming_width()!=4) {
        tx.set_response_status(tlm::TLM_BURST_ERROR_RESPONSE); return;
    }
    if (csr_base<=UINT64_MAX-0x10ff && addr>=csr_base+0x1000 && addr-csr_base<0x1100 && addr%4==0) {
        const auto off=unsigned(addr-csr_base-0x1000);
        if (tx.is_write()) {
            const auto value=get32(tx.get_data_ptr());
            bool strobes=true;
            if (auto* e=tx.get_byte_enable_ptr()) {
                const auto n=tx.get_byte_enable_length();strobes=n>0;
                for (unsigned i=0;n && i<4;++i) strobes=strobes && e[i%n]==TLM_BYTE_ENABLED;
            }
            bool legal=strobes && off==0 && (value==1 || value==2 || value==4);
            if (legal && value==1 && !isolate_req) { isolate_req=true;isolation_ack=false;recovery_ack=false;++isolation_epoch; }
            if (legal && value==2) {
                legal=isolation_ack && isolate_req && fabric_isolated && old_responses_blocked &&
                      (phase==Phase::FaultHold || (!owned && !offered && !pending));
                if (legal) { owned=offered=false; reset_clean();recovery_ack=true; }
            }
            if (legal && value==4) {
                legal=recovery_ack;
                if (legal) { isolate_req=isolation_ack=recovery_ack=false;isolation_samples=0; }
            }
            tx.set_response_status(legal ? tlm::TLM_OK_RESPONSE : tlm::TLM_COMMAND_ERROR_RESPONSE);
        } else {
            const auto value=off==4 ? unsigned(isolate_req)|(unsigned(isolation_ack)<<1)|(unsigned(recovery_ack)<<2) :
                             off==8 ? isolation_epoch : 0U;
            put32(tx.get_data_ptr(),value);tx.set_response_status(off<=16 ? tlm::TLM_OK_RESPONSE : tlm::TLM_ADDRESS_ERROR_RESPONSE);
        }
        return;
    }
    if (addr<csr_base || addr-csr_base>NPU_REG_MAX_ACTIONS || (addr-csr_base)%4) {
        tx.set_response_status(tlm::TLM_ADDRESS_ERROR_RESPONSE); return;
    }
    const auto off=static_cast<unsigned>(addr-csr_base);
    if (tx.is_write()) {
        if (auto* enables=tx.get_byte_enable_ptr()) {
            const auto count=tx.get_byte_enable_length();
            if (!count) { tx.set_response_status(tlm::TLM_BYTE_ENABLE_ERROR_RESPONSE); return; }
            for (unsigned i=0;i<4;++i) if (enables[i%count]!=TLM_BYTE_ENABLED) {
                tx.set_response_status(tlm::TLM_BYTE_ENABLE_ERROR_RESPONSE); return;
            }
        }
        tx.set_response_status(write_register(off,get32(tx.get_data_ptr())) ? tlm::TLM_OK_RESPONSE : tlm::TLM_COMMAND_ERROR_RESPONSE);
    } else {
        put32(tx.get_data_ptr(),read_register(off)); tx.set_response_status(tlm::TLM_OK_RESPONSE);
    }
}
void Npu::transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay) {
    if (delay!=sc_core::SC_ZERO_TIME) { wait(delay); delay=sc_core::SC_ZERO_TIME; }
    require(request==nullptr,"only one CSR initiator transaction at a time");
    BusRequest req{&tx,{}}; request=&req; ++bus_transactions; wait(req.done);
}
void Npu::clock_thread() {
    irq.write(false);
    while (true) {
        wait(period); ++cycles;
        BusRequest* serviced=request; request=nullptr;
        if (serviced) mmio(*serviced->tx); // pre-completion read/write legality
        if (isolate_req && phase==Phase::Busy) phase=Phase::Quiesce;
        // A result produced at this timestamp retires on a strictly later edge.
        // This removes SC_THREAD evaluation-order dependence at coincident times.
        if (pending && pending_time < sc_core::sc_time_stamp()) {
            pending=false;
            if (!pending_quiesced) {
                phase=Phase::FaultHold; error_code=current.kind==4 ? NPU_ERROR_DMA_WRITE_ERROR : NPU_ERROR_DMA_READ_ERROR;
                terminal_cycle=cycles;
                irq_status|=NPU_IRQ_STATUS_ERROR; // retained owner, no automatic recovery
            } else {
                owned=false; offered=false;
                if (phase==Phase::Quiesce) reset_clean();
                else if (!pending_ok) error(current.kind==4 ? NPU_ERROR_DMA_WRITE_ERROR :
                      (current.kind<2 ? NPU_ERROR_DMA_READ_ERROR : (current.kind==2 ? NPU_ERROR_COMPUTE_ERROR : NPU_ERROR_COLLECT_ERROR)));
                else if (++action_index==action_count) { phase=Phase::Done; irq_status|=NPU_IRQ_STATUS_DONE; terminal_cycle=cycles; }
            }
            retired.notify(sc_core::SC_ZERO_TIME);
        }
        if (phase==Phase::FaultHold && !isolate_req) { isolate_req=true;++isolation_epoch; }
        const bool safe=isolate_req && fabric_isolated && old_responses_blocked &&
            (phase==Phase::FaultHold || (!owned && !offered && !pending)) &&
            (domain_reset_done || (!owned && !offered && phase!=Phase::FaultHold));
        if (!safe) isolation_samples=0;
        else if (++isolation_samples>=2) isolation_ack=true;
        irq.write((irq_enable&irq_status)!=0);
        if (serviced) serviced->done.notify(sc_core::SC_ZERO_TIME);
        tick.notify(sc_core::SC_ZERO_TIME);
    }
}
Action Npu::describe() const {
    const unsigned q=(snapshot.k+63)/64, nt=(snapshot.n+7)/8, stride=3*q+2;
    Action a; a.index=action_index; a.tile=action_index/stride; a.job_id=job_count;
    const auto slot=action_index%stride;
    a.kind=slot<3*q ? slot%3 : slot-3*q+3; a.chunk=slot<3*q ? slot/3 : 0;
    a.rows=std::min(8U,snapshot.m-(a.tile/nt)*8); a.cols=std::min(8U,snapshot.n-(a.tile%nt)*8);
    a.valid_k=a.kind<3 ? std::min(64U,snapshot.k-a.chunk*64) : 0;
    a.clear=a.kind==0 && a.chunk==0; a.last_k=a.kind<3 && a.chunk+1==q;
    a.bytes=a.kind<2 ? 512 : (a.kind==2 ? 0 : 256);
    const auto offset=uint64_t(a.tile*q+a.chunk)*512;
    a.addr=a.kind==0 ? snapshot.a+offset : (a.kind==1 ? snapshot.b+offset : (a.kind==4 ? snapshot.c+uint64_t(a.tile)*256 : 0));
    return a;
}
void Npu::enabled_cycles(unsigned count) {
    for (unsigned i=0;i<count;) {
        wait(tick);
        if (!compute_ce || (ce_hold_period && cycles%ce_hold_period==0)) { ++compute_stalls; continue; }
        ++i; ++internal_cycles;
    }
}
bool Npu::transfer(const Action& a, bool& quiesced) {
    std::array<unsigned char,512> temp{};
    if (a.kind==4) { require(c_valid,"store before collector"); std::copy(cbuf.begin(),cbuf.end(),temp.begin()); }
    unsigned offset=0;
    while (offset<a.bytes) {
        const auto address=a.addr+offset;
        const unsigned bytes=std::min({128U,a.bytes-offset,static_cast<unsigned>(4096-(address&4095))});
        tlm::tlm_generic_payload tx;
        Integrity integrity;
        tx.set_command(a.kind==4 ? tlm::TLM_WRITE_COMMAND : tlm::TLM_READ_COMMAND);
        tx.set_address(address); tx.set_data_ptr(temp.data()+offset); tx.set_data_length(bytes); tx.set_streaming_width(bytes);
        tx.set_extension(&integrity);
        sc_core::sc_time delay=sc_core::SC_ZERO_TIME;
        const auto start=sc_core::sc_time_stamp(); dma->b_transport(tx,delay);
        if (delay!=sc_core::SC_ZERO_TIME) wait(delay);
        dma_cycles+=static_cast<uint64_t>((sc_core::sc_time_stamp()-start)/period);
        tx.clear_extension(&integrity);
        quiesced=integrity.quiesced;
        if (tx.get_response_status()!=tlm::TLM_OK_RESPONSE || !quiesced) return false;
        if (phase==Phase::Quiesce) return true; // retain and drain the issued burst only
        offset+=bytes;
    }
    if (a.kind==0) { abuf=temp; a_valid=true; b_valid=false; if (a.chunk==0) { c_valid=false; computed_chunks=0; } }
    if (a.kind==1) { bbuf=temp; b_valid=true; }
    return true;
}
bool Npu::execute(const Action& a, bool& quiesced) {
    if (a.kind<2 || a.kind==4) return transfer(a,quiesced);
    if (a.kind==2) {
        require(a_valid && b_valid && computed_chunks==a.chunk,"compute before complete operands");
        if (a.chunk==0) { acc.fill(0); ++accumulator_clears; enabled_cycles(1); }
        enabled_cycles(a.valid_k+15); // PRIME + K wave + 14 drain, functional LT abstraction
        for (unsigned k=0;k<a.valid_k;++k) for (unsigned r=0;r<a.rows;++r) for (unsigned c=0;c<a.cols;++c) {
            const int av=abuf[k*8+r]<128 ? abuf[k*8+r] : int(abuf[k*8+r])-256;
            const int bv=bbuf[k*8+c]<128 ? bbuf[k*8+c] : int(bbuf[k*8+c])-256;
            acc[r*8+c]+=av*bv; ++useful_macs;
            require(acc[r*8+c]>=std::numeric_limits<int32_t>::min() && acc[r*8+c]<=std::numeric_limits<int32_t>::max(),"INT32 accumulator overflow");
        }
        ++computed_chunks; a_valid=b_valid=false; return true;
    }
    require(computed_chunks==(snapshot.k+63)/64,"collector before all chunks");
    for (unsigned word=0;word<32;++word) {
        wait(tick); ++internal_cycles;
        for (unsigned x=0;x<2;++x) {
            const auto lane=2*word+x;
            const int64_t value=lane/8<a.rows && lane%8<a.cols ? acc[lane] : 0;
            put32(cbuf.data()+lane*4,static_cast<uint32_t>(value));
        }
    }
    c_valid=true; return true;
}
void Npu::worker() {
    while (true) {
        wait(launched);
        while (phase==Phase::Busy || phase==Phase::Quiesce) {
            current=describe(); current.token=++next_token; offered=true;
            offered_event.notify(sc_core::SC_ZERO_TIME);
            do { wait(tick); } while (!stage_ready);
            offered=false; owned=true; accepted.push_back(current); accepted_event.notify(sc_core::SC_ZERO_TIME);
            bool safe=true; const bool ok=execute(current,safe);
            pending_ok=ok; pending_quiesced=safe; pending=true; pending_time=sc_core::sc_time_stamp();
            completion_ready.notify(sc_core::SC_ZERO_TIME);
            wait(retired);
        }
    }
}
} // namespace npu
