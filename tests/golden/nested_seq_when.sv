module NestedSeqWhen (
    input logic clk,
    input logic rst,
    input logic cond,
    input logic en,
    input logic [7:0] next_value,
    output logic [7:0] y
);

  logic [7:0] state;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= 0;
    end else begin
      if (cond) begin
        if (en) begin
          state <= next_value;
        end
      end
    end
  end

  assign y = state;
endmodule
