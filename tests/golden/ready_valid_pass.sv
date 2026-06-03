module ReadyValidPass (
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
endmodule
