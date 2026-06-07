`include "build/sim/fsm_priority_arbiter_4.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  reg req2 = 0;
  reg req3 = 0;
  wire gnt0;
  wire gnt1;
  wire gnt2;
  wire gnt3;

  FsmPriorityArbiter4 dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_grant;
    input integer e0;
    input integer e1;
    input integer e2;
    input integer e3;
    input string label;
    begin
      if (gnt0 !== e0 || gnt1 !== e1 || gnt2 !== e2 || gnt3 !== e3) begin
        $display("FAIL: %s: expected %0d%0d%0d%0d got %0d%0d%0d%0d",
                 label, e0, e1, e2, e3, gnt0, gnt1, gnt2, gnt3);
        $finish;
      end
      if ((gnt0 + gnt1 + gnt2 + gnt3) > 1) begin
        $display("FAIL: %s: grants are not mutually exclusive", label);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_priority_arbiter_4 simulation");

    tick();
    rst = 0;
    tick();
    expect_grant(0, 0, 0, 0, "idle after reset");

    req3 = 1;
    tick();
    expect_grant(0, 0, 0, 1, "single lowest-priority request still grants");
    req3 = 0;
    tick();
    expect_grant(0, 0, 0, 1, "release cycle for req3");
    tick();
    expect_grant(0, 0, 0, 0, "idle after req3 release");

    req1 = 1;
    req2 = 1;
    req3 = 1;
    tick();
    expect_grant(0, 1, 0, 0, "lower index request beats req2/req3");
    req1 = 0;
    tick();
    expect_grant(0, 1, 0, 0, "release cycle for req1 priority handoff");
    tick();
    expect_grant(0, 0, 1, 0, "next asserted request req2 receives grant");
    req2 = 0;
    tick();
    expect_grant(0, 0, 1, 0, "release cycle for req2");
    tick();
    expect_grant(0, 0, 0, 1, "remaining req3 receives final grant");
    req3 = 0;
    tick();
    expect_grant(0, 0, 0, 1, "release cycle for req3 after cascade");
    tick();
    expect_grant(0, 0, 0, 0, "idle after cascading releases");

    req0 = 1;
    req1 = 1;
    req2 = 1;
    req3 = 1;
    tick();
    expect_grant(1, 0, 0, 0, "req0 dominates all simultaneous requests");

    $display("PASS: fsm_priority_arbiter_4");
    $finish;
  end
endmodule
