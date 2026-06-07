`include "build/sim/memory_accumulator_seed.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg start = 0;
  reg [3:0] addr = 0;
  reg [7:0] delta = 0;
  wire done;
  wire [7:0] result;

  MemoryAccumulatorSeed dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_outputs;
    input expected_done;
    input [7:0] expected_result;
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
    $display("TEST: memory_accumulator_seed simulation");

    dut.ram[4'h3] = 8'h10;

    tick();
    expect_outputs(0, 8'h00, "reset clears outputs");

    rst = 0;
    addr = 4'h3;
    delta = 8'h05;
    start = 1;
    tick();
    expect_outputs(0, 8'h00, "start captures address and delta");
    start = 0;

    tick();
    expect_outputs(0, 8'h00, "read phase loads memory value");
    tick();
    expect_outputs(0, 8'h00, "compute phase forms accumulated value");
    tick();
    expect_outputs(1, 8'h15, "writeback exposes updated result and done");

    tick();
    expect_outputs(0, 8'h15, "idle clears done but holds result register");

    addr = 4'h3;
    start = 1;
    delta = 8'h01;
    tick();
    start = 0;
    tick();
    tick();
    tick();
    expect_outputs(1, 8'h16, "memory writeback persists for next accumulation");

    $display("PASS: memory_accumulator_seed");
    $finish;
  end
endmodule
