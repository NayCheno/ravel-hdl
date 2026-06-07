`include "build/sim/nested_seq_when.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg cond = 0;
  reg en = 0;
  reg [7:0] next_value = 0;
  wire [7:0] y;

  NestedSeqWhen dut(.*);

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
    $display("TEST: nested_seq_when simulation");

    tick();
    expect_y(8'h00, "reset clears state");

    rst = 0;
    cond = 1;
    en = 0;
    next_value = 8'h22;
    tick();
    expect_y(8'h00, "outer when without inner enable holds state");

    en = 1;
    tick();
    expect_y(8'h22, "nested when updates state only when both guards hold");

    cond = 0;
    next_value = 8'h55;
    tick();
    expect_y(8'h22, "outer guard false prevents update even with inner enable");

    cond = 1;
    tick();
    expect_y(8'h55, "nested guard can update again on later cycle");

    $display("PASS: nested_seq_when");
    $finish;
  end
endmodule
