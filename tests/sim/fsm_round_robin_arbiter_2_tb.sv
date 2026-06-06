`include "build/sim/fsm_round_robin_arbiter_2.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  wire gnt0;
  wire gnt1;

  FsmRoundRobinArbiter2 dut(.*);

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
    $display("TEST: fsm_round_robin_arbiter_2 simulation");

    // --- Reset ---
    tick();
    rst = 0;
    tick();
    expect_grant(0, 0, "idle after reset");

    // --- Scenario 1: first contested request prefers req1 when last=0 ---
    req0 = 1;
    req1 = 1;
    tick();
    expect_grant(0, 1, "first contested request grants req1");
    tick();
    expect_grant(0, 1, "req1 grant holds while req1 remains asserted");
    req0 = 0;
    req1 = 0;
    tick();
    expect_grant(0, 1, "req1 release cycle records last=1");
    tick();
    expect_grant(0, 0, "idle after req1 release");

    // --- Scenario 2: second contested request rotates to req0 after last=1 ---
    req0 = 1;
    req1 = 1;
    tick();
    expect_grant(1, 0, "second contested request grants req0");
    tick();
    expect_grant(1, 0, "req0 grant holds while req0 remains asserted");
    req0 = 0;
    req1 = 0;
    tick();
    expect_grant(1, 0, "req0 release cycle records last=0");
    tick();
    expect_grant(0, 0, "idle after req0 release");

    // --- Scenario 3: single-request paths still grant the requesting side ---
    req1 = 1;
    tick();
    expect_grant(0, 1, "single req1 grants gnt1");
    req1 = 0;
    tick();
    expect_grant(0, 1, "single req1 release cycle");
    tick();
    expect_grant(0, 0, "idle after single req1 release");

    req0 = 1;
    tick();
    expect_grant(1, 0, "single req0 grants gnt0");
    req0 = 0;
    tick();
    expect_grant(1, 0, "single req0 release cycle");
    tick();
    expect_grant(0, 0, "idle after single req0 release");

    $display("PASS: fsm_round_robin_arbiter_2");
    $finish;
  end
endmodule
