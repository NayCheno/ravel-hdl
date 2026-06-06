`default_nettype none

// Expected passing seed for the generated FIFO property skeleton.
module fifo_property_pass (
  input logic clk,
  input logic rst
);
  logic push;
  logic pop;
  logic full;
  logic empty;
  int step;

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

  always_comb begin
    push = 1'b0;
    pop = 1'b0;
    full = 1'b0;
    empty = 1'b0;

    case (step)
      0: begin
        push = 1'b1;
        empty = 1'b1;
      end
      1: begin
        push = 1'b1;
      end
      2: begin
        pop = 1'b1;
        full = 1'b1;
      end
      3: begin
        pop = 1'b1;
      end
      4: begin
        push = 1'b1;
        pop = 1'b1;
        empty = 1'b1;
      end
      5: begin
        push = 1'b1;
        pop = 1'b1;
        full = 1'b1;
      end
      default: begin
      end
    endcase
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      step <= 0;
    end else begin
      step <= step + 1;
    end
  end
endmodule

`default_nettype wire
