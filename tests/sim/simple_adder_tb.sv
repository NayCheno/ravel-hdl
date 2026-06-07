`include "build/sim/simple_adder.sv"

module tb;
  reg [7:0] a = 0;
  reg [7:0] b = 0;
  wire [7:0] sum;

  SimpleAdder dut(.*);

  task expect_sum;
    input [7:0] lhs;
    input [7:0] rhs;
    input [7:0] expected;
    input string label;
    begin
      a = lhs;
      b = rhs;
      #1;
      if (sum !== expected) begin
        $display("FAIL: %s expected sum=%0d got %0d", label, expected, sum);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: simple_adder simulation");

    expect_sum(8'd0, 8'd0, 8'd0, "zero plus zero");
    expect_sum(8'd3, 8'd5, 8'd8, "small integers add");
    expect_sum(8'd200, 8'd55, 8'd255, "near maximum add without wrap");
    expect_sum(8'd255, 8'd1, 8'd0, "u8 addition wraps as emitted SV");

    $display("PASS: simple_adder");
    $finish;
  end
endmodule
