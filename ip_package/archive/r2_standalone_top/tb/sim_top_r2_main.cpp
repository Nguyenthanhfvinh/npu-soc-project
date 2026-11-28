#include "Vnpu_top_r2_tb.h"
#include "verilated.h"

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    Vnpu_top_r2_tb* top = new Vnpu_top_r2_tb;
    top->clk_i = 0;
    top->rst_ni = 0;
    for (int i = 0; i < 10; ++i) {
        top->clk_i = !top->clk_i;
        top->eval();
    }
    top->rst_ni = 1;
    while (!Verilated::gotFinish()) {
        top->clk_i = !top->clk_i;
        top->eval();
    }
    delete top;
    return 0;
}
