`include "build/sim/dual_port_mem.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg [3:0] addr_a = 0;
  reg [3:0] addr_b = 0;
  reg [7:0] wdata = 0;
  reg wen = 0;
  wire [7:0] out_a;
  wire [7:0] out_b;

  DualPortMem dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_outputs;
    input [7:0] exp_a;
    input [7:0] exp_b;
    input string label;
    begin
      if (out_a !== exp_a || out_b !== exp_b) begin
        $display("FAIL: %s expected out_a=0x%0h out_b=0x%0h got out_a=0x%0h out_b=0x%0h",
                 label, exp_a, exp_b, out_a, out_b);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: dual_port_mem simulation");

    dut.ram[4'h2] = 8'h22;
    dut.ram[4'h5] = 8'h55;

    tick();
    expect_outputs(8'h00, 8'h00, "reset clears both read registers");

    rst = 0;
    addr_a = 4'h2;
    addr_b = 4'h5;
    tick();
    expect_outputs(8'h22, 8'h55, "independent reads return both addresses");

    wen = 1;
    addr_a = 4'h2;
    addr_b = 4'h2;
    wdata = 8'h99;
    tick();
    wen = 0;
    expect_outputs(8'h22, 8'h22, "shared write cycle returns previous stored value");

    tick();
    expect_outputs(8'h99, 8'h99, "next cycle reads back updated shared address");

    addr_a = 4'h2;
    addr_b = 4'h5;
    tick();
    expect_outputs(8'h99, 8'h55, "second port retains independent address contents");

    $display("PASS: dual_port_mem");
    $finish;
  end
endmodule
