`include "build/sim/fsm_memory_guarded.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg fire = 0;
  reg wen = 0;
  reg [3:0] addr = 0;
  reg [7:0] wdata = 0;
  wire [7:0] y;

  FsmMemoryGuarded dut(.*);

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
    $display("TEST: fsm_memory_guarded simulation");

    tick();
    expect_y(8'h00, "reset clears output register");

    rst = 0;
    fire = 0;
    wen = 1;
    addr = 4'h1;
    wdata = 8'h99;
    tick();
    expect_y(8'h00, "no fire prevents idle write");

    tick();
    expect_y(8'h00, "no fire in busy phase also prevents readback");

    fire = 1;
    tick();
    fire = 0;
    expect_y(8'h00, "idle fire performs write before any guarded read");

    fire = 1;
    wen = 0;
    tick();
    fire = 0;
    expect_y(8'h99, "busy fire after guarded write reads stored value");

    tick();
    expect_y(8'h99, "idle phase after first transaction preserves output");
    tick();
    expect_y(8'h99, "busy phase returns machine to idle for next guarded write");

    addr = 4'h2;
    wdata = 8'h3c;
    wen = 1;
    fire = 1;
    tick();
    wen = 0;
    fire = 1;
    tick();
    fire = 0;
    expect_y(8'h3c, "paired fire across idle/busy phases writes and reads second address");

    $display("PASS: fsm_memory_guarded");
    $finish;
  end
endmodule
