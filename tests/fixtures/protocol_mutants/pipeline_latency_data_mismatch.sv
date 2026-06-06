`default_nettype none

// Expected failing seed for the generated pipeline latency monitor.
module pipeline_latency_data_mismatch (
  input logic clk,
  input logic rst
);
  logic in_fire;
  logic [31:0] in_data;
  logic out_fire;
  logic [31:0] out_data;

  ravel_pipeline_latency_monitor #(
    .DATA_WIDTH(32),
    .LATENCY(1)
  ) monitor_i (
    .clk(clk),
    .rst(rst),
    .in_fire(in_fire),
    .in_data(in_data),
    .out_fire(out_fire),
    .out_data(out_data)
  );

  always_ff @(posedge clk) begin
    if (rst) begin
      in_fire <= 1'b0;
      in_data <= 32'h0;
      out_fire <= 1'b0;
      out_data <= 32'h0;
    end else begin
      in_fire <= 1'b1;
      in_data <= in_data + 32'h1;
      out_fire <= in_fire;
      out_data <= in_data + 32'h10;
    end
  end
endmodule

`default_nettype wire
