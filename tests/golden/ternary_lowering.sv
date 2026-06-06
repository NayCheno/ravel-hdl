module TernaryLowering (
    input logic [7:0] a,
    input logic [7:0] b,
    output logic [7:0] y
);

  logic [8:0] sum;
  logic overflow;

  always_comb begin
    sum = ({{1{1'b0}}, a} + {{1{1'b0}}, b});
    overflow = (sum > 9'(255));
  end

  assign y = (overflow ? 255 : sum[7:0]);
endmodule
