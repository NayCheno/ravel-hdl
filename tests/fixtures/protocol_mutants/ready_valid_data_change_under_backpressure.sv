`default_nettype none

// Expected failing seed for the generated ready/valid hold monitor.
module ready_valid_data_change_under_backpressure (
  input logic clk,
  input logic rst
);
  logic valid;
  logic ready;
  logic data;

  ravel_ready_valid_hold_monitor #(
    .DATA_WIDTH(1)
  ) monitor_i (
    .clk(clk),
    .rst(rst),
    .valid(valid),
    .ready(ready),
    .data(data)
  );

  always_ff @(posedge clk) begin
    if (rst) begin
      valid <= 1'b1;
      ready <= 1'b0;
      data <= 1'b0;
    end else begin
      valid <= 1'b1;
      ready <= 1'b0;
      data <= ~data;
    end
  end
endmodule

`default_nettype wire
