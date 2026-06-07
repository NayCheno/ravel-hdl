`include "build/sim/memory_accumulator.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg start = 0;
  reg [15:0] base_addr = 0;
  reg [15:0] length = 0;
  wire done;
  wire [31:0] result;

  MemoryAccumulator dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_outputs;
    input expected_done;
    input [31:0] expected_result;
    input string label;
    begin
      if (done !== expected_done || result !== expected_result) begin
        $display("FAIL: %s expected done=%0d result=0x%0h got done=%0d result=0x%0h",
                 label, expected_done, expected_result, done, result);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: memory_accumulator simulation");

    dut.ram[16'h0010] = 32'd7;
    dut.ram[16'h0011] = 32'd11;
    dut.ram[16'h0012] = 32'd5;

    tick();
    expect_outputs(0, 32'd0, "reset clears outputs");

    rst = 0;
    base_addr = 16'h0010;
    length = 16'd3;
    start = 1;
    tick();
    expect_outputs(0, 32'd0, "start launches accumulation from idle");
    start = 0;

    tick();
    expect_outputs(0, 32'd0, "read first element");
    tick();
    expect_outputs(0, 32'd0, "accumulate first element");
    tick();
    expect_outputs(0, 32'd0, "read second element");
    tick();
    expect_outputs(0, 32'd0, "accumulate second element");
    tick();
    expect_outputs(0, 32'd0, "read third element");
    tick();
    expect_outputs(1, 32'd23, "done/result assert after final accumulation");

    tick();
    expect_outputs(1, 32'd23, "done/result hold in Done state");

    $display("PASS: memory_accumulator");
    $finish;
  end
endmodule
