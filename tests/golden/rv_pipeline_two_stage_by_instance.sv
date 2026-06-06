module ReadyValidStage (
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

module ReadyValidPipelineTwoStage (
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  logic mid_valid;
  logic mid_ready;
  logic [31:0] mid_data;

  ReadyValidStage stage0 (
    .in_valid(in_valid),
    .in_ready(in_ready),
    .in_data(in_data),
    .out_valid(mid_valid),
    .out_ready(mid_ready),
    .out_data(mid_data)
  );
  ReadyValidStage stage1 (
    .in_valid(mid_valid),
    .in_ready(mid_ready),
    .in_data(mid_data),
    .out_valid(out_valid),
    .out_ready(out_ready),
    .out_data(out_data)
  );

endmodule
