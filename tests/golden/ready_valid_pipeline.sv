module ReadyValidPipeline (
    input logic clk,
    input logic rst,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  logic fire;
  logic stall;
  logic valid_reg;
  logic [31:0] data_reg;

  always_comb begin
    fire = (in_valid ? in_ready : 0);
    stall = (out_valid ? (out_ready ? 0 : 1) : 0);
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      valid_reg <= 0;
      data_reg <= 0;
    end else begin
      valid_reg <= (fire ? 1 : (stall ? valid_reg : 0));
      data_reg <= (fire ? in_data : data_reg);
    end
  end

  assign in_ready = (valid_reg ? out_ready : 1);
  assign out_valid = valid_reg;
  assign out_data = data_reg;
endmodule
