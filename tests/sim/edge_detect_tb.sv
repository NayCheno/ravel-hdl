`include "build/sim/edge_detect.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg sig = 0;
  wire pulse;

  EdgeDetect dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_pulse;
    input expected;
    input string label;
    begin
      if (pulse !== expected) begin
        $display("FAIL: %s expected pulse=%0d got %0d", label, expected, pulse);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: edge_detect simulation");

    tick();
    expect_pulse(0, "reset clears pulse");

    rst = 0;
    tick();
    expect_pulse(0, "idle low input has no pulse");

    sig = 1;
    tick();
    expect_pulse(1, "rising edge emits one-cycle pulse");
    tick();
    expect_pulse(0, "steady high input clears pulse");

    sig = 0;
    tick();
    expect_pulse(0, "falling edge does not emit pulse");
    sig = 1;
    tick();
    expect_pulse(1, "second rising edge emits pulse again");

    $display("PASS: edge_detect");
    $finish;
  end
endmodule
