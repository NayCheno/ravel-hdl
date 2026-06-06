`include "build/sim/fsm_arbiter.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  wire grant0;
  wire grant1;

  Arbiter dut(.*);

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
      if (grant0 !== expected0 || grant1 !== expected1) begin
        $display("FAIL: %s: expected grant0=%0d grant1=%0d, got grant0=%0d grant1=%0d",
                 label, expected0, expected1, grant0, grant1);
        $finish;
      end
      if (grant0 === 1 && grant1 === 1) begin
        $display("FAIL: %s: grants are not mutually exclusive", label);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_arbiter simulation");

    // --- Reset ---
    tick();
    rst = 0;
    tick();
    expect_grant(0, 0, "idle after reset");

    // --- Scenario 1: req1-only path grants request 1 ---
    req1 = 1;
    tick();
    expect_grant(0, 1, "req1-only grants request 1");
    tick();
    expect_grant(0, 1, "grant1 holds while req1 remains asserted");
    req1 = 0;
    tick();
    expect_grant(0, 1, "req1 release cycle returns toward idle");
    tick();
    expect_grant(0, 0, "idle after req1 release");

    // --- Scenario 2: req0-only path grants request 0 ---
    req0 = 1;
    tick();
    expect_grant(1, 0, "req0-only grants request 0");
    tick();
    expect_grant(1, 0, "grant0 holds while req0 remains asserted");
    req0 = 0;
    tick();
    expect_grant(1, 0, "req0 release cycle returns toward idle");
    tick();
    expect_grant(0, 0, "idle after req0 release");

    // --- Scenario 3: simultaneous requests choose req0 priority ---
    req0 = 1;
    req1 = 1;
    tick();
    expect_grant(1, 0, "simultaneous requests grant req0 priority");
    tick();
    expect_grant(1, 0, "req0 priority holds while req0 remains asserted");

    // If req0 drops while req1 remains high, the FSM returns through idle and
    // then grants req1 on the next cycle.
    req0 = 0;
    tick();
    expect_grant(1, 0, "req0 release cycle keeps prior grant");
    tick();
    expect_grant(0, 1, "req1 receives grant after req0 releases");
    req1 = 0;
    tick();
    expect_grant(0, 1, "req1 release cycle after priority handoff");
    tick();
    expect_grant(0, 0, "idle after priority handoff release");

    $display("PASS: fsm_arbiter");
    $finish;
  end
endmodule
