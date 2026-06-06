module ExtendedOperatorLowering (
    input logic [7:0] a,
    input logic [7:0] b,
    input logic [7:0] c,
    input logic [2:0] sh,
    output logic [7:0] y,
    output logic [7:0] z
);

  assign y = (((a * b) / c) % b);
  assign z = (((~(a & b)) | c) << sh);
endmodule
