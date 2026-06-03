module ReadyValidWhen (
    input logic clk,
    input logic rst,
    output logic fired,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  logic seen;

  always_ff @(posedge clk) begin
    if (rst) begin
      seen <= 0;
    end else begin
      if ((in_valid && in_ready)) begin
        seen <= 1;
      end
    end
  end

  assign in_ready = out_ready;
  assign out_valid = in_valid;
  assign out_data = in_data;
  assign fired = seen;
endmodule
