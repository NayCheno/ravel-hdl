module MemoryAccumulator (
    input logic clk,
    input logic rst,
    input logic start,
    input logic [15:0] base_addr,
    input logic [15:0] length,
    output logic done,
    output logic [31:0] result
);

  localparam logic [1:0] AccState_Idle = 2'd0;
  localparam logic [1:0] AccState_Read = 2'd1;
  localparam logic [1:0] AccState_Accumulate = 2'd2;
  localparam logic [1:0] AccState_Done = 2'd3;

  logic [1:0] state;
  logic [15:0] idx;
  logic [31:0] acc;
  logic [31:0] rdata;
  logic done_reg;
  logic [31:0] result_reg;
  logic [31:0] ram [0:65535];

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= AccState_Idle;
      idx <= 0;
      acc <= 0;
      rdata <= 0;
      done_reg <= 0;
      result_reg <= 0;
    end else begin
      case (state)
        AccState_Idle: begin
          done_reg <= 0;
          if ((start == 1)) begin
            idx <= 0;
            acc <= 0;
            result_reg <= 0;
            state <= ((length == 16'(0)) ? AccState_Done : AccState_Read);
          end
        end
        AccState_Read: begin
          state <= AccState_Accumulate;
          rdata <= ram[(base_addr + idx)];
        end
        AccState_Accumulate: begin
          acc <= (acc + rdata);
          if (((idx + 1) == length)) begin
            result_reg <= (acc + rdata);
            done_reg <= 1;
            state <= AccState_Done;
          end else begin
            idx <= (idx + 1);
            state <= AccState_Read;
          end
        end
        AccState_Done: begin
          done_reg <= 1;
          if ((start == 0)) begin
            state <= AccState_Idle;
          end
        end
        default: begin
          done_reg <= 0;
          state <= AccState_Idle;
        end
      endcase
    end
  end

  assign done = done_reg;
  assign result = result_reg;
endmodule
