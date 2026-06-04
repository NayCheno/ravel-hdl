module FsmTraffic (
    input logic clk,
    input logic rst,
    output logic red,
    output logic green
);

  logic [3:0] cnt;

  always_ff @(posedge clk) begin
    if (rst) begin
      cnt <= 0;
    end else begin
      cnt <= ((cnt == 5) ? 0 : (cnt + 1));
    end
  end

  assign red = ((cnt < 3) ? 1 : 0);
  assign green = ((cnt < 3) ? 0 : 1);
endmodule
