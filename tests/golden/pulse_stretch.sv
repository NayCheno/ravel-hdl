module PulseStretch (
    input logic clk,
    input logic rst,
    input logic sig,
    output logic stretched
);

  logic [3:0] count;
  logic active;

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 0;
      active <= 0;
    end else begin
      active <= ((sig == 1) ? 1 : ((count == 4'(0)) ? 0 : active));
      count <= ((sig == 1) ? 4 : ((count == 4'(0)) ? 0 : (count - 1)));
    end
  end

  assign stretched = active;
endmodule
