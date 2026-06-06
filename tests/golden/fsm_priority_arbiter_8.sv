module FsmPriorityArbiter8 (
    input logic clk,
    input logic rst,
    input logic req0,
    input logic req1,
    input logic req2,
    input logic req3,
    input logic req4,
    input logic req5,
    input logic req6,
    input logic req7,
    output logic gnt0,
    output logic gnt1,
    output logic gnt2,
    output logic gnt3,
    output logic gnt4,
    output logic gnt5,
    output logic gnt6,
    output logic gnt7
);

  localparam logic [3:0] ArbState_Idle = 4'd0;
  localparam logic [3:0] ArbState_Grant0 = 4'd1;
  localparam logic [3:0] ArbState_Grant1 = 4'd2;
  localparam logic [3:0] ArbState_Grant2 = 4'd3;
  localparam logic [3:0] ArbState_Grant3 = 4'd4;
  localparam logic [3:0] ArbState_Grant4 = 4'd5;
  localparam logic [3:0] ArbState_Grant5 = 4'd6;
  localparam logic [3:0] ArbState_Grant6 = 4'd7;
  localparam logic [3:0] ArbState_Grant7 = 4'd8;

  logic [3:0] state;
  logic g0;
  logic g1;
  logic g2;
  logic g3;
  logic g4;
  logic g5;
  logic g6;
  logic g7;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= ArbState_Idle;
      g0 <= 0;
      g1 <= 0;
      g2 <= 0;
      g3 <= 0;
      g4 <= 0;
      g5 <= 0;
      g6 <= 0;
      g7 <= 0;
    end else begin
      case (state)
        ArbState_Idle: begin
          g0 <= ((req0 == 1) ? 1 : 0);
          g1 <= (((req0 == 0) && (req1 == 1)) ? 1 : 0);
          g2 <= ((((req0 == 0) && (req1 == 0)) && (req2 == 1)) ? 1 : 0);
          g3 <= (((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 1)) ? 1 : 0);
          g4 <= ((((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 0)) && (req4 == 1)) ? 1 : 0);
          g5 <= (((((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 0)) && (req4 == 0)) && (req5 == 1)) ? 1 : 0);
          g6 <= ((((((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 0)) && (req4 == 0)) && (req5 == 0)) && (req6 == 1)) ? 1 : 0);
          g7 <= (((((((((req0 == 0) && (req1 == 0)) && (req2 == 0)) && (req3 == 0)) && (req4 == 0)) && (req5 == 0)) && (req6 == 0)) && (req7 == 1)) ? 1 : 0);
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
                end else begin
                  if ((req4 == 1)) begin
                    state <= ArbState_Grant4;
                  end else begin
                    if ((req5 == 1)) begin
                      state <= ArbState_Grant5;
                    end else begin
                      if ((req6 == 1)) begin
                        state <= ArbState_Grant6;
                      end else begin
                        if ((req7 == 1)) begin
                          state <= ArbState_Grant7;
                        end
                      end
                    end
                  end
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
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
          if ((req0 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant1: begin
          g0 <= 0;
          g1 <= 1;
          g2 <= 0;
          g3 <= 0;
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
          if ((req1 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant2: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 1;
          g3 <= 0;
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
          if ((req2 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant3: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 1;
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
          if ((req3 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant4: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          g4 <= 1;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
          if ((req4 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant5: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          g4 <= 0;
          g5 <= 1;
          g6 <= 0;
          g7 <= 0;
          if ((req5 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant6: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          g4 <= 0;
          g5 <= 0;
          g6 <= 1;
          g7 <= 0;
          if ((req6 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        ArbState_Grant7: begin
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 1;
          if ((req7 == 0)) begin
            state <= ArbState_Idle;
          end
        end
        default: begin
          state <= ArbState_Idle;
          g0 <= 0;
          g1 <= 0;
          g2 <= 0;
          g3 <= 0;
          g4 <= 0;
          g5 <= 0;
          g6 <= 0;
          g7 <= 0;
        end
      endcase
    end
  end

  assign gnt0 = g0;
  assign gnt1 = g1;
  assign gnt2 = g2;
  assign gnt3 = g3;
  assign gnt4 = g4;
  assign gnt5 = g5;
  assign gnt6 = g6;
  assign gnt7 = g7;

  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g1 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g2 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g3 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g4 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g5 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g2 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g3 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g4 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g5 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g1 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g3 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g4 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g5 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g2 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g3 == 1) && (g4 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g3 == 1) && (g5 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g3 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g3 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g4 == 1) && (g5 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g4 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g4 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g5 == 1) && (g6 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g5 == 1) && (g7 == 1)))));
  assert property (@(posedge clk) disable iff (rst) ((!((g6 == 1) && (g7 == 1)))));
endmodule
