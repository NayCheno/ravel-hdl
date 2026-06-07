`include "build/sim/seq_when_else_memory.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg sel = 0;
  reg wen_a = 0;
  reg wen_b = 0;
  reg [3:0] addr_a = 0;
  reg [3:0] addr_b = 0;
  reg [7:0] data_a = 0;
  reg [7:0] data_b = 0;
  wire [7:0] y;

  SeqWhenElseMemory dut(.*);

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
    $display("TEST: seq_when_else_memory simulation");

    tick();
    expect_y(8'h00, "reset clears read register");

    rst = 0;
    sel = 1;
    wen_a = 1;
    addr_a = 4'h3;
    data_a = 8'h3a;
    tick();
    wen_a = 0;
    expect_y(8'hxx, "selected branch A sees previous unknown data on write cycle");

    tick();
    expect_y(8'h3a, "selected branch A reads back stored value");

    sel = 0;
    wen_b = 1;
    addr_b = 4'h7;
    data_b = 8'h7b;
    tick();
    wen_b = 0;
    expect_y(8'hxx, "selected branch B sees previous unknown data on write cycle");

    tick();
    expect_y(8'h7b, "selected branch B reads back stored value");

    sel = 1;
    tick();
    expect_y(8'h3a, "switching selection returns branch A value");

    $display("PASS: seq_when_else_memory");
    $finish;
  end
endmodule
