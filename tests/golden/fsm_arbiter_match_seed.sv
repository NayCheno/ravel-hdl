module FsmArbiterMatchSeed (
    input logic clk,
    input logic rst,
    input logic req0,
    input logic req1,
    output logic gnt0,
    output logic gnt1
);

  localparam logic [1:0] ArbState_Idle = 2'd0;
  localparam logic [1:0] ArbState_Grant0 = 2'd1;
  localparam logic [1:0] ArbState_Grant1 = 2'd2;

  logic [1:0] state;
  logic grant0;
  logic grant1;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= ArbState_Idle;
      grant0 <= 0;
      grant1 <= 0;
    end else begin
      case (state)
        ArbState_Idle: begin
          grant0 <= 0;
          grant1 <= 0;
          if ((req0 == 1)) begin
            state <= ArbState_Grant0;
          end else begin
            if ((req1 == 1)) begin
              state <= ArbState_Grant1;
            end
          end
        end
        ArbState_Grant0: begin
          grant0 <= 1;
          grant1 <= 0;
          if ((req0 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant1: begin
          grant0 <= 0;
          grant1 <= 1;
          if ((req1 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        default: begin
          state <= ArbState_Idle;
          grant0 <= 0;
          grant1 <= 0;
        end
      endcase
    end
  end

  assign gnt0 = grant0;
  assign gnt1 = grant1;
endmodule
