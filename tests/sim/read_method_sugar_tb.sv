`include "build/sim/read_method_sugar.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg [3:0] addr = 0;
  wire [7:0] y;

  ReadMethodSugar dut(.*);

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
    $display("TEST: read_method_sugar simulation");

    dut.ram[4'h1] = 8'h11;
    dut.ram[4'h9] = 8'h99;

    tick();
    expect_y(8'h00, "reset clears read register");

    rst = 0;
    addr = 4'h1;
    tick();
    expect_y(8'h11, "method sugar reads first address");

    addr = 4'h9;
    tick();
    expect_y(8'h99, "method sugar reads second address");

    $display("PASS: read_method_sugar");
    $finish;
  end
endmodule
