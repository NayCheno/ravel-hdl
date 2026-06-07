`include "build/sim/counter.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg en = 0;
  wire [7:0] value;

  Counter dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_value;
    input [7:0] expected;
    input string label;
    begin
      if (value !== expected) begin
        $display("FAIL: %s expected value=%0d got %0d", label, expected, value);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: counter simulation");

    tick();
    expect_value(0, "reset clears count");

    rst = 0;
    en = 1;
    tick();
    expect_value(1, "enabled counter increments");
    tick();
    expect_value(2, "counter increments again");

    en = 0;
    tick();
    expect_value(2, "disabled counter holds value");

    en = 1;
    tick();
    expect_value(3, "counter resumes incrementing");

    $display("PASS: counter");
    $finish;
  end
endmodule
