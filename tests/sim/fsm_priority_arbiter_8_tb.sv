`include "build/sim/fsm_priority_arbiter_8.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  reg req2 = 0;
  reg req3 = 0;
  reg req4 = 0;
  reg req5 = 0;
  reg req6 = 0;
  reg req7 = 0;
  wire gnt0;
  wire gnt1;
  wire gnt2;
  wire gnt3;
  wire gnt4;
  wire gnt5;
  wire gnt6;
  wire gnt7;

  FsmPriorityArbiter8 dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_index;
    input integer expected;
    input string label;
    integer observed;
    begin
      observed = -1;
      if (gnt0) observed = 0;
      if (gnt1) observed = 1;
      if (gnt2) observed = 2;
      if (gnt3) observed = 3;
      if (gnt4) observed = 4;
      if (gnt5) observed = 5;
      if (gnt6) observed = 6;
      if (gnt7) observed = 7;
      if ((gnt0 + gnt1 + gnt2 + gnt3 + gnt4 + gnt5 + gnt6 + gnt7) > 1) begin
        $display("FAIL: %s: grants are not mutually exclusive", label);
        $finish;
      end
      if (observed !== expected) begin
        $display("FAIL: %s: expected grant index %0d got %0d", label, expected, observed);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_priority_arbiter_8 simulation");

    tick();
    rst = 0;
    tick();
    expect_index(-1, "idle after reset");

    req7 = 1;
    tick();
    expect_index(7, "single req7 is granted");
    req7 = 0;
    tick();
    expect_index(7, "release cycle for req7");
    tick();
    expect_index(-1, "idle after req7 release");

    req2 = 1;
    req5 = 1;
    req7 = 1;
    tick();
    expect_index(2, "lowest asserted index wins among sparse requests");
    req2 = 0;
    tick();
    expect_index(2, "release cycle for req2");
    tick();
    expect_index(5, "next asserted request wins after req2 releases");
    req5 = 0;
    tick();
    expect_index(5, "release cycle for req5");
    tick();
    expect_index(7, "req7 receives final grant in cascade");
    req7 = 0;
    tick();
    expect_index(7, "release cycle for req7 after cascade");
    tick();
    expect_index(-1, "idle after cascade release");

    req0 = 1;
    req1 = 1;
    req2 = 1;
    req3 = 1;
    req4 = 1;
    req5 = 1;
    req6 = 1;
    req7 = 1;
    tick();
    expect_index(0, "req0 dominates all simultaneous requests");

    $display("PASS: fsm_priority_arbiter_8");
    $finish;
  end
endmodule
