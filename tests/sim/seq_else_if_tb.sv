`include "build/sim/seq_else_if.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg cond = 0;
  reg alt = 0;
  reg fallback = 0;
  wire y;

  SeqElseIf dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_y;
    input expected;
    input string label;
    begin
      if (y !== expected) begin
        $display("FAIL: %s expected y=%0d got %0d", label, expected, y);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: seq_else_if simulation");

    tick();
    expect_y(0, "reset clears register");

    rst = 0;
    cond = 1;
    alt = 0;
    fallback = 0;
    tick();
    expect_y(1, "primary when branch wins");

    cond = 0;
    alt = 1;
    fallback = 1;
    tick();
    expect_y(0, "else-if branch overrides fallback");

    cond = 0;
    alt = 0;
    fallback = 1;
    tick();
    expect_y(1, "else branch uses fallback value");

    $display("PASS: seq_else_if");
    $finish;
  end
endmodule
