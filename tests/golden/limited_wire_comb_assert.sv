module LimitedSurface (
    input logic clk,
    input logic rst,
    input logic [7:0] a,
    output logic [7:0] y
);

  logic [7:0] tmp;
  logic [7:0] acc;

  always_comb begin
    tmp = a;
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      acc <= 0;
    end else begin
      acc <= tmp;
    end
  end

  assign y = acc;

  // RavelHDL assertions are preserved as comments in the v0.1 SV emitter.
  // assert never tmp == 8'hff;
endmodule
