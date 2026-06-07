`include "build/sim/pulse_stretch.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg sig = 0;
  wire stretched;

  PulseStretch dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_stretched;
    input expected;
    input string label;
    begin
      if (stretched !== expected) begin
        $display("FAIL: %s expected stretched=%0d got %0d", label, expected, stretched);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: pulse_stretch simulation");

    tick();
    expect_stretched(0, "reset clears active state");

    rst = 0;
    sig = 1;
    tick();
    expect_stretched(1, "high input immediately activates stretch");

    sig = 0;
    tick();
    expect_stretched(1, "stretch holds for countdown cycle 1");
    tick();
    expect_stretched(1, "stretch holds for countdown cycle 2");
    tick();
    expect_stretched(1, "stretch holds for countdown cycle 3");
    tick();
    expect_stretched(1, "stretch holds for countdown cycle 4");
    tick();
    expect_stretched(0, "stretch clears after countdown expires");

    $display("PASS: pulse_stretch");
    $finish;
  end
endmodule
