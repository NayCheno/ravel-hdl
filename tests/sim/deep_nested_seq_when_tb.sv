`include "build/sim/deep_nested_seq_when.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg cond = 0;
  reg en = 0;
  reg gate = 0;
  wire y;

  DeepNestedSeqWhen dut(.*);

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
    $display("TEST: deep_nested_seq_when simulation");

    tick();
    expect_y(0, "reset clears register");

    rst = 0;
    cond = 1;
    en = 1;
    gate = 0;
    tick();
    expect_y(0, "missing innermost gate prevents update");

    gate = 1;
    tick();
    expect_y(1, "all three nested guards set register");

    cond = 0;
    en = 0;
    gate = 0;
    tick();
    expect_y(1, "register holds after nested update");

    $display("PASS: deep_nested_seq_when");
    $finish;
  end
endmodule
