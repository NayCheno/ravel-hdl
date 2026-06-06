`default_nettype none

// Expected failing seed for the generated FIFO property skeleton.
module fifo_pop_when_empty (
  input logic clk,
  input logic rst
);
  logic push;
  logic pop;
  logic full;
  logic empty;

  ravel_fifo_property_skeleton #(
    .DATA_WIDTH(8),
    .DEPTH(4)
  ) monitor_i (
    .clk(clk),
    .rst(rst),
    .push(push),
    .pop(pop),
    .full(full),
    .empty(empty)
  );

  always_ff @(posedge clk) begin
    if (rst) begin
      push <= 1'b0;
      pop <= 1'b0;
      full <= 1'b0;
      empty <= 1'b1;
    end else begin
      push <= 1'b0;
      pop <= 1'b1;
      full <= 1'b0;
      empty <= 1'b1;
    end
  end
endmodule

`default_nettype wire
