module SinglePortRead (
    input logic clk,
    input logic rst,
    input logic [3:0] addr,
    output logic [7:0] data
);

  logic [7:0] rdata;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata <= 0;
    end else begin
      rdata <= ram[addr];
    end
  end

  assign data = rdata;
endmodule
