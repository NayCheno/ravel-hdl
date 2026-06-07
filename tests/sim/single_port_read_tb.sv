`include "build/sim/single_port_read.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg [3:0] addr = 0;
  wire [7:0] data;

  SinglePortRead dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_data;
    input [7:0] expected;
    input string label;
    begin
      if (data !== expected) begin
        $display("FAIL: %s expected data=0x%0h got 0x%0h", label, expected, data);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: single_port_read simulation");

    dut.ram[4'h2] = 8'h2a;
    dut.ram[4'h7] = 8'h77;

    tick();
    expect_data(8'h00, "reset clears read register");

    rst = 0;
    addr = 4'h2;
    tick();
    expect_data(8'h2a, "read returns initialized memory word");

    addr = 4'h7;
    tick();
    expect_data(8'h77, "subsequent address returns second word");

    addr = 4'h2;
    tick();
    expect_data(8'h2a, "can return to original address");

    $display("PASS: single_port_read");
    $finish;
  end
endmodule
