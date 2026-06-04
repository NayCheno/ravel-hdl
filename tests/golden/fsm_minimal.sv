module FsmMinimal (
    input logic clk,
    input logic rst,
    input logic start,
    input logic done,
    output logic busy
);

  localparam logic State_Idle = 1'd0;
  localparam logic State_Busy = 1'd1;

  logic state;
  logic busy_reg;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= State_Idle;
      busy_reg <= 0;
    end else begin
      case (state)
        State_Idle: begin
          busy_reg <= 0;
          if (start) begin
            state <= State_Busy;
          end
        end
        State_Busy: begin
          busy_reg <= 1;
          if (done) begin
            state <= State_Idle;
          end
        end
        default: begin
          state <= State_Idle;
          busy_reg <= 0;
        end
      endcase
    end
  end

  assign busy = busy_reg;
endmodule
