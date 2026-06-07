`include "build/sim/fsm_minimal.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg start = 0;
  reg done = 0;
  wire busy;

  FsmMinimal dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_busy;
    input expected;
    input string label;
    begin
      if (busy !== expected) begin
        $display("FAIL: %s expected busy=%0d got %0d", label, expected, busy);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_minimal simulation");

    tick();
    expect_busy(0, "reset clears busy");

    rst = 0;
    start = 1;
    tick();
    expect_busy(0, "start transition takes effect next state cycle");

    start = 0;
    tick();
    expect_busy(1, "busy asserted in Busy state");
    tick();
    expect_busy(1, "busy holds until done");

    done = 1;
    tick();
    expect_busy(1, "done transition returns toward idle");
    done = 0;
    tick();
    expect_busy(0, "busy clears after returning to Idle");

    $display("PASS: fsm_minimal");
    $finish;
  end
endmodule
