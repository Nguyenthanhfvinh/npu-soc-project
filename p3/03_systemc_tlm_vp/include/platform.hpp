#pragma once
#include <systemc>
#include <tlm>
#include <tlm_utils/simple_initiator_socket.h>
#include <tlm_utils/simple_target_socket.h>
#include <array>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>
#include "npu_csr.h"

namespace npu {
inline const sc_core::sc_time period(10, sc_core::SC_NS);
void require(bool condition, const std::string& message);
std::string hex64(uint64_t value);
uint32_t get32(const unsigned char* data);
void put32(unsigned char* data, uint32_t value);

// Test-target integrity extension, not an AXI tag or physical isolation proof.
struct Integrity : tlm::tlm_extension<Integrity> {
    bool quiesced = true;
    tlm::tlm_extension_base* clone() const override { return new Integrity(*this); }
    void copy_from(const tlm::tlm_extension_base& value) override {
        quiesced = static_cast<const Integrity&>(value).quiesced;
    }
};
struct Region { uint64_t first, last; }; // inclusive; represents the final uint64 byte
struct Image {
    std::string name;
    uint64_t base;
    std::vector<unsigned char> bytes;
    bool writable;
};
struct Burst {
    uint64_t addr, begin_ps, end_ps;
    unsigned beats;
    bool write, success, quiesced;
    int response;
};

struct Memory : sc_core::sc_module {
    tlm_utils::simple_target_socket<Memory> socket{"socket"};
    std::vector<Image> images;
    std::vector<Burst> bursts;
    int64_t fault_index = -1;
    unsigned fault_code = 1, extra_cycles = 0, stall_period = 0, periodic_cycles = 0;
    bool unsafe_fault = false;
    sc_core::sc_event issued;
    explicit Memory(sc_core::sc_module_name name);
    void map(const std::string& name, uint64_t base, const std::vector<unsigned char>& data, bool writable);
    Image& image(const std::string& name);
    void transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
};

enum class Phase { Idle, Busy, Done, Error, Quiesce, FaultHold };
struct Job { uint32_t m=0, n=0, k=0; uint64_t a=0, b=0, c=0; };
struct Action {
    unsigned index=0, kind=0, tile=0, chunk=0, bytes=0, rows=0, cols=0, valid_k=0, job_id=0;
    uint64_t addr=0, token=0;
    bool clear=false, last_k=false;
};
struct BusRequest {
    tlm::tlm_generic_payload* tx;
    sc_core::sc_event done;
};

struct Npu : sc_core::sc_module {
    tlm_utils::simple_target_socket<Npu> csr{"csr"};
    tlm_utils::simple_initiator_socket<Npu> dma{"dma"};
    sc_core::sc_out<bool> irq{"irq"};
    sc_core::sc_event tick, offered_event, accepted_event, completion_ready;
    // Harness stimulus ports. These are not MMIO registers or a CPU ISS.
    bool stage_ready = true, compute_ce = true;
    unsigned ce_hold_period = 0, dma_bits = 64;
    uint64_t csr_base = 0, cycles = 0, internal_cycles = 0, dma_cycles = 0;
    uint64_t compute_stalls = 0, useful_macs = 0, accumulator_clears = 0;
    uint64_t next_token = 0, bus_transactions = 0;
    uint64_t job_start_cycle = 0, terminal_cycle = 0;
    std::vector<Region> regions;
    std::vector<Action> accepted;
    bool offered = false, owned = false;
    // Separate supervisor interface; never a writable "verified" proof bit.
    bool fabric_isolated=false, old_responses_blocked=false, domain_reset_done=false;
    bool isolate_req=false, isolation_ack=false, recovery_ack=false;
    unsigned isolation_samples=0, isolation_epoch=0;
    Action current;
    Phase phase = Phase::Idle;
    uint32_t irq_enable = 0, irq_status = 0, error_code = 0, rejection = 0;
    uint32_t action_index = 0, action_count = 0, job_count = 0;
    std::array<uint32_t, 9> config{};
    Job snapshot;
    SC_HAS_PROCESS(Npu);
    explicit Npu(sc_core::sc_module_name name);
    uint32_t status() const;
    Action describe() const;
    void transport(tlm::tlm_generic_payload& tx, sc_core::sc_time& delay);
private:
    BusRequest* request = nullptr;
    sc_core::sc_event launched, retired;
    bool pending = false, pending_ok = false, pending_quiesced = true;
    sc_core::sc_time pending_time = sc_core::SC_ZERO_TIME;
    std::array<unsigned char, 512> abuf{}, bbuf{};
    std::array<unsigned char, 256> cbuf{};
    std::array<int64_t, 64> acc{};
    bool a_valid=false, b_valid=false, c_valid=false;
    unsigned computed_chunks=0;
    void clock_thread();
    void worker();
    void reset_clean();
    void clear_job();
    void mmio(tlm::tlm_generic_payload& tx);
    bool write_register(unsigned offset, uint32_t value);
    uint32_t read_register(unsigned offset) const;
    uint32_t validate(const Job& job) const;
    void start();
    void error(uint32_t code);
    bool transfer(const Action& action, bool& quiesced);
    bool execute(const Action& action, bool& quiesced);
    void enabled_cycles(unsigned count);
};
} // namespace npu
