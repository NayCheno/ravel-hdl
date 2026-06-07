`include "build/sim/single_port_mem.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg wen = 0;
  reg [3:0] addr = 0;
  reg [31:0] wdata = 0;
  wire [31:0] rdata_out;

  SinglePortMem dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_data;
    input [31:0] expected;
    input string label;
    begin
      if (rdata_out !== expected) begin
        $display("FAIL: %s expected rdata=0x%0h got 0x%0h", label, expected, rdata_out);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: single_port_mem simulation");

    tick();
    expect_data(32'h0, "reset clears read register");
    rst = 0;

    addr = 4'h3;
    wdata = 32'hcafe_babe;
    wen = 1;
    tick();
    expect_data(32'hx, "read-first write cycle exposes prior unknown data");

    wen = 0;
    tick();
    expect_data(32'hcafe_babe, "next read returns written data");

    addr = 4'h4;
    wdata = 32'h1234_5678;
    wen = 1;
    tick();
    wen = 0;
    tick();
    expect_data(32'h1234_5678, "independent address stores second value");

    addr = 4'h3;
    tick();
    expect_data(32'hcafe_babe, "original address retains first value");

    $display("PASS: single_port_mem");
    $finish;
  end
endmodule
