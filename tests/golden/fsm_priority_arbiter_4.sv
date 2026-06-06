module FsmPriorityArbiter4 (
    input logic clk,
    input logic rst,
    input logic req0,
    input logic req1,
    input logic req2,
    input logic req3,
    output logic gnt0,
    output logic gnt1,
    output logic gnt2,
    output logic gnt3
);

  localparam logic [2:0] ArbState_Idle = 3'd0;
  localparam logic [2:0] ArbState_Grant0 = 3'd1;
  localparam logic [2:0] ArbState_Grant1 = 3'd2;
  localparam logic [2:0] ArbState_Grant2 = 3'd3;
  localparam logic [2:0] ArbState_Grant3 = 3'd4;

  logic [2:0] state;
  logic g0;
  logic g1;
  logic g2;
  logic g3;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= ArbState_Idle;
      g0 <= 0;
      g1 <= 0;
      g2 <= 0;
      g3 <= 0;
    end else begin
      case (state)
        ArbState_Idle: begin
          g0 <= ((req0 == 1) ? 1 : 0);
          g1 <= (((req0 == 0) && (req1 == 1)) ? 1 : 0);
          g2 <= ((((req0 == 0) && (req1 == 0)) && (req2 == 1)) ? 1 : 0);
          g3 <= (((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 1)) ? 1 : 0);
          if ((req0 == 1)) begin
            state <= ArbState_Grant0;
          end else begin
            if ((req1 == 1)) begin
              state <= ArbState_Grant1;
            end else begin
              if ((req2 == 1)) begin
                state <= ArbState_Grant2;
              end else begin
                if ((req3 == 1)) begin
                  state <= ArbState_Grant3;
                end
              end
            end
          end
        end
        ArbState_Grant0: begin
          g0 <= 1;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          if ((req0 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant1: begin
          g0 <= 0;
          g1 <= 1;
          g2 <= 0;
          g3 <= 0;
          if ((req1 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant2: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 1;
          g3 <= 0;
          if ((req2 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant3: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 1;
          if ((req3 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        default: begin
          state <= ArbState_Idle;
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
        end
      endcase
    end
  end

  assign gnt0 = g0;
  assign gnt1 = g1;
  assign gnt2 = g2;
  assign gnt3 = g3;

  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g1 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g2 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g3 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g2 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g3 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g3 == 1)))));
endmodule
