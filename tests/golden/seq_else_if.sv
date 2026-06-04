module SeqElseIf (
    input logic clk,
    input logic rst,
    input logic cond,
    input logic alt,
    input logic fallback,
    output logic y
);

  logic r;

  always_ff @(posedge clk) begin
    if (rst) begin
      r <= 0;
    end else begin
      if (cond) begin
        r <= 1;
      end else begin
        if (alt) begin
          r <= 0;
        end else begin
          r <= fallback;
        end
      end
    end
  end

  assign y = r;
endmodule
