module Arbiter (
    input logic clk,
    input logic rst,
    input logic req0,
    input logic req1,
    output logic grant0,
    output logic grant1
);

  localparam logic [1:0] ArbState_Idle = 2'd0;
  localparam logic [1:0] ArbState_Grant0 = 2'd1;
  localparam logic [1:0] ArbState_Grant1 = 2'd2;

  logic [1:0] state;
  logic g0;
  logic g1;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= ArbState_Idle;
      g0 <= 0;
      g1 <= 0;
    end else begin
      case (state)
        ArbState_Idle: begin
          g0 <= ((req0 == 1) ? 1 : 0);
          g1 <= (((req0 == 0) && (req1 == 1)) ? 1 : 0);
          if ((req0 == 1)) begin
            state <= ArbState_Grant0;
          end else begin
            if ((req1 == 1)) begin
              state <= ArbState_Grant1;
            end
          end
        end
        ArbState_Grant0: begin
          g0 <= 1;
          g1 <= 0;
          if ((req0 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant1: begin
          g0 <= 0;
          g1 <= 1;
          if ((req1 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        default: begin
          state <= ArbState_Idle;
          g0 <= 0;
          g1 <= 0;
        end
      endcase
    end
  end

  assign grant0 = g0;
  assign grant1 = g1;

  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g1 == 1)))));
endmodule
