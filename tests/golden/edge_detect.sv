module EdgeDetect (
    input logic clk,
    input logic rst,
    input logic sig,
    output logic pulse
);

  logic prev;
  logic out;

  always_ff @(posedge clk) begin
    if (rst) begin
      prev <= 0;
      out <= 0;
    end else begin
      prev <= sig;
      out <= (((sig == 1) && (prev == 0)) ? 1 : 0);
    end
  end

  assign pulse = out;
endmodule
