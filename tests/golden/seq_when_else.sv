module SeqWhenElse (
    input logic clk,
    input logic rst,
    input logic cond,
    input logic [7:0] a,
    input logic [7:0] b,
    output logic [7:0] y
);

  logic [7:0] state;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= 0;
    end else begin
      if (cond) begin
        state <= a;
      end else begin
        state <= b;
      end
    end
  end

  assign y = state;
endmodule
