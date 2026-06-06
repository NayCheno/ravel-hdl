`default_nettype none

// Expected passing seed for the generated ready/valid hold monitor.
module ready_valid_hold_pass (
  input logic clk,
  input logic rst
);
  logic valid;
  logic ready;
  logic [7:0] data;
  int step;

  ravel_ready_valid_hold_monitor #(
    .DATA_WIDTH(8)
  ) monitor_i (
    .clk(clk),
    .rst(rst),
    .valid(valid),
    .ready(ready),
    .data(data)
  );

  always_comb begin
    valid = 1'b0;
    ready = 1'b1;
    data = 8'h00;

    case (step)
      0, 1: begin
        valid = 1'b1;
        ready = 1'b0;
        data = 8'h24;
      end
      2: begin
        valid = 1'b1;
        ready = 1'b1;
        data = 8'h24;
      end
      4, 5: begin
        valid = 1'b1;
        ready = 1'b0;
        data = 8'h42;
      end
      6: begin
        valid = 1'b1;
        ready = 1'b1;
        data = 8'h42;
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
