module SinglePortMem (
    input logic clk,
    input logic rst,
    input logic wen,
    input logic [3:0] addr,
    input logic [31:0] wdata,
    output logic [31:0] rdata_out
);

  logic [31:0] rdata;
  logic [31:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata <= 0;
    end else begin
      if (wen) begin
        ram[addr] <= wdata;
      end
      rdata <= ram[addr];
    end
  end

  assign rdata_out = rdata;
endmodule
