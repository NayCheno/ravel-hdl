module DualPortMem (
    input logic clk,
    input logic rst,
    input logic [3:0] addr_a,
    input logic [3:0] addr_b,
    input logic [7:0] wdata,
    input logic wen,
    output logic [7:0] out_a,
    output logic [7:0] out_b
);

  logic [7:0] rdata_a;
  logic [7:0] rdata_b;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata_a <= 0;
      rdata_b <= 0;
    end else begin
      rdata_a <= ram[addr_a];
      rdata_b <= ram[addr_b];
      if (wen) begin
        ram[addr_a] <= wdata;
      end
    end
  end

  assign out_a = rdata_a;
  assign out_b = rdata_b;
endmodule
