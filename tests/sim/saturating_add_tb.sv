`include "build/sim/saturating_add.sv"

module tb;
  reg [7:0] a = 0;
  reg [7:0] b = 0;
  reg [2:0] sh = 0;
  reg signed [7:0] signed_in = 0;
  wire [7:0] y;
  wire [7:0] product;
  wire [7:0] quotient;
  wire [7:0] remainder;
  wire [7:0] shifted_left;
  wire [7:0] shifted_right;
  wire [7:0] bitmix;
  wire signed [8:0] signed_wide;
  wire any_order;

  SaturatingAdd dut(.*);

  task expect_outputs;
    input [7:0] exp_y;
    input [7:0] exp_product;
    input [7:0] exp_quotient;
    input [7:0] exp_remainder;
    input [7:0] exp_left;
    input [7:0] exp_right;
    input [7:0] exp_bitmix;
    input signed [8:0] exp_signed_wide;
    input exp_any_order;
    input string label;
    begin
      #1;
      if (y !== exp_y || product !== exp_product || quotient !== exp_quotient ||
          remainder !== exp_remainder || shifted_left !== exp_left || shifted_right !== exp_right ||
          bitmix !== exp_bitmix || signed_wide !== exp_signed_wide || any_order !== exp_any_order) begin
        $display("FAIL: %s", label);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: saturating_add simulation");

    a = 8'd200;
    b = 8'd100;
    sh = 3'd2;
    signed_in = -8'sd3;
    expect_outputs(8'd255, 8'd32, 8'd2, 8'd0, 8'd32, 8'd50, 8'hcc, -9'sd3, 1'b1,
                   "saturating overflow and helper outputs");

    a = 8'd9;
    b = 8'd0;
    sh = 3'd1;
    signed_in = 8'sd12;
    expect_outputs(8'd9, 8'd0, 8'd9, 8'd0, 8'd18, 8'd4, 8'hf7, 9'sd12, 1'b1,
                   "denominator guard and non-overflow outputs");

    $display("PASS: saturating_add");
    $finish;
  end
endmodule
