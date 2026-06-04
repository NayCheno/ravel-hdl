module ReadMethodSugar (
    input logic clk,
    input logic rst,
    input logic [3:0] addr,
    output logic [7:0] y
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

  assign y = rdata;
endmodule
