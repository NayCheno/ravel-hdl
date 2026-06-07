`include "build/sim/fsm_priority_arbiter_2.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  wire gnt0;
  wire gnt1;

  FsmPriorityArbiter2 dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_grant;
    input integer expected0;
    input integer expected1;
    input string label;
    begin
      if (gnt0 !== expected0 || gnt1 !== expected1) begin
        $display("FAIL: %s: expected gnt0=%0d gnt1=%0d, got gnt0=%0d gnt1=%0d",
                 label, expected0, expected1, gnt0, gnt1);
        $finish;
      end
      if (gnt0 === 1 && gnt1 === 1) begin
        $display("FAIL: %s: grants are not mutually exclusive", label);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_priority_arbiter_2 simulation");

    tick();
    rst = 0;
    tick();
    expect_grant(0, 0, "idle after reset");

    req1 = 1;
    tick();
    expect_grant(0, 1, "single req1 grants request 1");
    req1 = 0;
    tick();
    expect_grant(0, 1, "req1 release cycle");
    tick();
    expect_grant(0, 0, "idle after req1 release");

    req0 = 1;
    req1 = 1;
    tick();
    expect_grant(1, 0, "simultaneous requests grant req0 priority");
    tick();
    expect_grant(1, 0, "priority grant holds while req0 stays high");
    req0 = 0;
    tick();
    expect_grant(1, 0, "req0 release cycle retains prior grant");
    tick();
    expect_grant(0, 1, "req1 receives grant after req0 releases");
    req1 = 0;
    tick();
    expect_grant(0, 1, "req1 release cycle after handoff");
    tick();
    expect_grant(0, 0, "idle after handoff release");

    $display("PASS: fsm_priority_arbiter_2");
    $finish;
  end
endmodule
