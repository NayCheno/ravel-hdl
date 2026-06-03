module HelperLowering (
    input logic [7:0] a,
    input logic signed [7:0] b,
    output logic [8:0] y,
    output logic signed [8:0] z,
    output logic [3:0] w
);

  assign y = {{1{1'b0}}, a};
  assign z = {{1{b[7]}}, b};
  assign w = a[3:0];
endmodule
