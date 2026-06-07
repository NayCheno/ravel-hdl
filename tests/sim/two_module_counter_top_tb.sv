`include "build/sim/two_module_counter_top.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg en = 0;
  wire [7:0] value;

  CounterTop dut(.*);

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
        $display("FAIL: %s: expected value=%0d got value=%0d", label, expected, value);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: two_module_counter_top simulation");

    tick();
    expect_value(0, "reset clears nested counter");

    rst = 0;
    en = 1;
    tick();
    expect_value(1, "instance forwards enable to child counter");
    tick();
    expect_value(2, "child state advances through top-level output");

    en = 0;
    tick();
    expect_value(2, "disabled child counter holds value");

    en = 1;
    tick();
    expect_value(3, "counter resumes after enable returns");

    $display("PASS: two_module_counter_top");
    $finish;
  end
endmodule
