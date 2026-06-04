module FsmMemory (
    input logic clk,
    input logic rst,
    input logic wen,
    input logic [3:0] addr,
    input logic [7:0] wdata,
    output logic [7:0] y
);

  localparam logic State_Idle = 1'd0;
  localparam logic State_Busy = 1'd1;

  logic state;
  logic [7:0] rdata;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= State_Idle;
      rdata <= 0;
    end else begin
      case (state)
        State_Idle: begin
          state <= State_Busy;
          if (wen) begin
            ram[addr] <= wdata;
          end
        end
        State_Busy: begin
          state <= State_Idle;
          rdata <= ram[addr];
        end
      endcase
    end
  end

  assign y = rdata;
endmodule
