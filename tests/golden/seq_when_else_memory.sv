module SeqWhenElseMemory (
    input logic clk,
    input logic rst,
    input logic sel,
    input logic wen_a,
    input logic wen_b,
    input logic [3:0] addr_a,
    input logic [3:0] addr_b,
    input logic [7:0] data_a,
    input logic [7:0] data_b,
    output logic [7:0] y
);

  logic [7:0] rdata;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata <= 0;
    end else begin
      if (sel) begin
        if (wen_a) begin
          ram[addr_a] <= data_a;
        end
        rdata <= ram[addr_a];
      end else begin
        if (wen_b) begin
          ram[addr_b] <= data_b;
        end
        rdata <= ram[addr_b];
      end
    end
  end

  assign y = rdata;
endmodule
