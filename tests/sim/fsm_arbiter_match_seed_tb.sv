`include "build/sim/fsm_arbiter_match_seed.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg req0 = 0;
  reg req1 = 0;
  wire gnt0;
  wire gnt1;

  FsmArbiterMatchSeed dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_grants;
    input expected0;
    input expected1;
    input string label;
    begin
      if (gnt0 !== expected0 || gnt1 !== expected1) begin
        $display("FAIL: %s expected gnt0=%0d gnt1=%0d got gnt0=%0d gnt1=%0d",
                 label, expected0, expected1, gnt0, gnt1);
        $finish;
      end
      if (gnt0 === 1 && gnt1 === 1) begin
        $display("FAIL: %s grants are not mutually exclusive", label);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_arbiter_match_seed simulation");

    tick();
    expect_grants(0, 0, "reset clears grants");

    rst = 0;
    req1 = 1;
    tick();
    expect_grants(0, 0, "idle takes one cycle to transition to Grant1");
    tick();
    expect_grants(0, 1, "req1-only request reaches Grant1");
    req1 = 0;
    tick();
    expect_grants(0, 1, "grant1 holds until request drops");
    tick();
    expect_grants(0, 0, "returns to idle after req1 release");

    req0 = 1;
    req1 = 1;
    tick();
    expect_grants(0, 0, "idle takes one cycle to transition to Grant0");
    tick();
    expect_grants(1, 0, "req0 wins priority in match seed arbiter");
    req0 = 0;
    tick();
    expect_grants(1, 0, "grant0 holds until req0 drops");
    tick();
    expect_grants(0, 0, "returns to idle after req0 release even if req1 stays high");
    tick();
    expect_grants(0, 0, "idle reevaluates req1 on next cycle");
    tick();
    expect_grants(0, 1, "req1 then receives grant after re-entry through idle");

    $display("PASS: fsm_arbiter_match_seed");
    $finish;
  end
endmodule
