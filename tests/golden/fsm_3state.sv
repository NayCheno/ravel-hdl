module Fsm3State (
    input logic clk,
    input logic rst,
    input logic pulse,
    output logic [1:0] state_val
);

  localparam logic [1:0] State_Idle = 2'd0;
  localparam logic [1:0] State_Busy = 2'd1;
  localparam logic [1:0] State_Done = 2'd2;

  logic [1:0] state;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= State_Idle;
    end else begin
      case (state)
        State_Idle: begin
          state <= ((pulse == 1) ? State_Busy : State_Idle);
        end
        State_Busy: begin
          state <= State_Done;
        end
        State_Done: begin
          state <= State_Idle;
        end
        default: begin
        end
      endcase
    end
  end

  assign state_val = state;
endmodule
