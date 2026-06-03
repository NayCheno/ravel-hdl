module BooleanLowering (
    input logic a,
    input logic b,
    output logic y,
    output logic z
);

  assign y = ((!a) || b);
  assign z = (1'b1 && (!1'b0));
endmodule
