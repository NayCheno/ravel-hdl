module SyncFifoCore (
    input logic clk,
    input logic rst,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  localparam logic [31:0] DEPTH = 4;

  logic [1:0] rptr;
  logic [1:0] wptr;
  logic [2:0] count;
  logic [31:0] read_data_reg;
  logic [31:0] data [0:3];

  always_ff @(posedge clk) begin
    if (rst) begin
      rptr <= 0;
      wptr <= 0;
      count <= 0;
      read_data_reg <= 0;
    end else begin
      count <= ((count + ((in_valid && in_ready) ? 1 : 0)) - ((out_valid && out_ready) ? 1 : 0));
      read_data_reg <= data[rptr];
      if ((in_valid && in_ready)) begin
        wptr <= (wptr + 1);
        data[wptr] <= in_data;
      end
      if ((out_valid && out_ready)) begin
        rptr <= (rptr + 1);
      end
    end
  end

  assign in_ready = ((32'(count) < DEPTH) ? 1 : 0);
  assign out_valid = ((count != 3'(0)) ? 1 : 0);
  assign out_data = read_data_reg;
endmodule

module FifoWrapper (
    input logic clk,
    input logic rst,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  SyncFifoCore fifo0 (
    .clk(clk),
    .rst(rst),
    .in_valid(in_valid),
    .in_ready(in_ready),
    .in_data(in_data),
    .out_valid(out_valid),
    .out_ready(out_ready),
    .out_data(out_data)
  );

endmodule
