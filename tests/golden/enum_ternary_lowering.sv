module EnumTernaryLowering (
    input logic clk,
    input logic rst,
    input logic sel,
    output logic y
);

  localparam logic State_Idle = 1'd0;
  localparam logic State_Busy = 1'd1;

  logic state;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= State_Idle;
    end else begin
      state <= (sel ? State_Busy : State_Idle);
    end
  end

  assign y = sel;
endmodule
