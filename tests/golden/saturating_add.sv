module SaturatingAdd (
    input logic [7:0] a,
    input logic [7:0] b,
    input logic [2:0] sh,
    input logic signed [7:0] signed_in,
    output logic [7:0] y,
    output logic [7:0] product,
    output logic [7:0] quotient,
    output logic [7:0] remainder,
    output logic [7:0] shifted_left,
    output logic [7:0] shifted_right,
    output logic [7:0] bitmix,
    output logic signed [8:0] signed_wide,
    output logic any_order
);

  logic [8:0] sum;
  logic overflow;
  logic [7:0] denom;
  logic [7:0] product_w;
  logic [7:0] quotient_w;
  logic [7:0] remainder_w;
  logic [7:0] shifted_left_w;
  logic [7:0] shifted_right_w;
  logic [7:0] bitmix_w;
  logic signed [8:0] signed_wide_w;
  logic cmp_le;
  logic cmp_ge;
  logic any_order_w;

  always_comb begin
    sum = ({{1{1'b0}}, a} + {{1{1'b0}}, b});
    overflow = (sum > 9'(255));
    denom = ((b == 8'(0)) ? 1 : b);
    product_w = (a * b);
    quotient_w = (a / denom);
    remainder_w = (a % denom);
    shifted_left_w = (a << sh);
    shifted_right_w = (a >> sh);
    bitmix_w = ((a & b) | (a ^ (~b)));
    signed_wide_w = {{1{signed_in[7]}}, signed_in};
    cmp_le = (a <= b);
    cmp_ge = (a >= b);
    any_order_w = (cmp_le || cmp_ge);
  end

  assign y = (overflow ? 255 : sum[7:0]);
  assign product = product_w;
  assign quotient = quotient_w;
  assign remainder = remainder_w;
  assign shifted_left = shifted_left_w;
  assign shifted_right = shifted_right_w;
  assign bitmix = bitmix_w;
  assign signed_wide = signed_wide_w;
  assign any_order = any_order_w;
endmodule
