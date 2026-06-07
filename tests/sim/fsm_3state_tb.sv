`include "build/sim/fsm_3state.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg pulse = 0;
  wire [1:0] state_val;

  Fsm3State dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_state;
    input [1:0] expected;
    input string label;
    begin
      if (state_val !== expected) begin
        $display("FAIL: %s expected state=0x%0h got 0x%0h", label, expected, state_val);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_3state simulation");

    tick();
    expect_state(2'd0, "reset starts in Idle");

    rst = 0;
    pulse = 0;
    tick();
    expect_state(2'd0, "idle without pulse stays idle");

    pulse = 1;
    tick();
    expect_state(2'd1, "pulse advances Idle to Busy");
    pulse = 0;
    tick();
    expect_state(2'd2, "Busy advances to Done");
    tick();
    expect_state(2'd0, "Done returns to Idle");

    $display("PASS: fsm_3state");
    $finish;
  end
endmodule
