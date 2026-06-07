`include "build/sim/seq_when_else.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg cond = 0;
  reg [7:0] a = 0;
  reg [7:0] b = 0;
  wire [7:0] y;

  SeqWhenElse dut(.*);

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
    $display("TEST: seq_when_else simulation");

    tick();
    expect_y(8'h00, "reset clears state");

    rst = 0;
    cond = 1;
    a = 8'h12;
    b = 8'h34;
    tick();
    expect_y(8'h12, "when branch loads a");

    cond = 0;
    a = 8'h56;
    b = 8'h78;
    tick();
    expect_y(8'h78, "else branch loads b");

    cond = 1;
    a = 8'h9a;
    tick();
    expect_y(8'h9a, "when branch can overwrite prior else value");

    $display("PASS: seq_when_else");
    $finish;
  end
endmodule
