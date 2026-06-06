`default_nettype none

// Expected failing seed for the generated arbiter fairness monitor.
module arbiter_fairness_repeat_grant (
  input logic clk,
  input logic rst
);
  logic req0;
  logic req1;
  logic grant0;
  logic grant1;
  int step;

  ravel_arbiter_fairness_monitor monitor_i (
    .clk(clk),
    .rst(rst),
    .req0(req0),
    .req1(req1),
    .grant0(grant0),
    .grant1(grant1)
  );

  always_ff @(posedge clk) begin
    if (rst) begin
      req0 <= 1'b0;
      req1 <= 1'b0;
      grant0 <= 1'b0;
      grant1 <= 1'b0;
      step <= 0;
    end else begin
      step <= step + 1;
      req0 <= 1'b1;
      req1 <= 1'b1;
      grant0 <= 1'b0;
      grant1 <= step == 0 || step == 2 || step == 4;
    end
  end
endmodule

`default_nettype wire
