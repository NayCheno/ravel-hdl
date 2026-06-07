`include "build/sim/fsm_traffic.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  wire red;
  wire green;

  FsmTraffic dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_lights;
    input expected_red;
    input expected_green;
    input string label;
    begin
      if (red !== expected_red || green !== expected_green) begin
        $display("FAIL: %s expected red=%0d green=%0d got red=%0d green=%0d",
                 label, expected_red, expected_green, red, green);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_traffic simulation");

    tick();
    expect_lights(1, 0, "reset starts in red phase");

    rst = 0;
    tick();
    expect_lights(1, 0, "count 1 remains red");
    tick();
    expect_lights(1, 0, "count 2 remains red");
    tick();
    expect_lights(0, 1, "count 3 switches to green");
    tick();
    expect_lights(0, 1, "count 4 remains green");
    tick();
    expect_lights(0, 1, "count 5 remains green");
    tick();
    expect_lights(1, 0, "counter wraps back to red");

    $display("PASS: fsm_traffic");
    $finish;
  end
endmodule
