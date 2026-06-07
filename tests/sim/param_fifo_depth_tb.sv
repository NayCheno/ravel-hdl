`include "build/sim/param_fifo_depth.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  ParamFifoDepth dut(.*);

  always #5 clk = ~clk;

  task push;
    input [31:0] val;
    begin
      in_valid = 1;
      in_data = val;
      @(posedge clk); #1;
      in_valid = 0;
      $display("  OK: pushed 0x%0h", val);
    end
  endtask

  task pop_expect;
    input [31:0] expected;
    input string label;
    begin
      out_ready = 1;
      @(posedge clk); #1;
      out_ready = 0;
      if (out_data !== expected) begin
        $display("FAIL: %s expected out_data=0x%0h got 0x%0h", label, expected, out_data);
        $finish;
      end
      $display("  OK: %s -> 0x%0h", label, out_data);
    end
  endtask

  initial begin
    $display("TEST: param_fifo_depth simulation");

    @(posedge clk); #1;
    rst = 0;
    @(posedge clk); #1;

    if (in_ready !== 1 || out_valid !== 0) begin
      $display("FAIL: parameterized FIFO should be empty after reset");
      $finish;
    end
    $display("  OK: empty after reset with DEPTH=BASE_DEPTH=4");

    push(32'h01);
    push(32'h02);
    push(32'h03);
    push(32'h04);

    if (in_ready !== 0 || out_valid !== 1) begin
      $display("FAIL: parameterized FIFO should be full after four pushes");
      $finish;
    end
    $display("  OK: depth parameter drives full threshold at four entries");

    pop_expect(32'h01, "param fifo pop[0]");
    pop_expect(32'h02, "param fifo pop[1]");
    pop_expect(32'h03, "param fifo pop[2]");
    pop_expect(32'h04, "param fifo pop[3]");

    if (out_valid !== 0 || in_ready !== 1) begin
      $display("FAIL: parameterized FIFO should be empty after drain");
      $finish;
    end
    $display("  OK: parameterized FIFO drains in order");

    $display("PASS: param_fifo_depth");
    $finish;
  end
endmodule
