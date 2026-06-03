module ReadyValidFire (
    output logic in_fire,
    output logic out_fire,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  assign in_ready = out_ready;
  assign out_valid = in_valid;
  assign out_data = in_data;
  assign in_fire = (in_valid && in_ready);
  assign out_fire = (out_valid && out_ready);
endmodule
