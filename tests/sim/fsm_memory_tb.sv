`include "build/sim/fsm_memory.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg wen = 0;
  reg [3:0] addr = 0;
  reg [7:0] wdata = 0;
  wire [7:0] y;

  FsmMemory dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_y;
    input [7:0] expected;
    input string label;
    begin
      if (y !== expected) begin
        $display("FAIL: %s expected y=0x%0h got 0x%0h", label, expected, y);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: fsm_memory simulation");

    tick();
    expect_y(8'h00, "reset clears output register");

    rst = 0;
    wen = 1;
    addr = 4'h4;
    wdata = 8'h5a;
    tick();
    expect_y(8'h00, "idle write does not update output immediately");

    wen = 0;
    tick();
    expect_y(8'h5a, "busy read returns previously written data");

    addr = 4'h6;
    wdata = 8'hc3;
    wen = 1;
    tick();
    expect_y(8'h5a, "second write preserves old output during idle phase");
    wen = 0;
    tick();
    expect_y(8'hc3, "next busy phase reads second address");

    addr = 4'h4;
    tick();
    expect_y(8'hc3, "idle phase before returning to first address");
    tick();
    expect_y(8'h5a, "readback from first address is retained");

    $display("PASS: fsm_memory");
    $finish;
  end
endmodule
