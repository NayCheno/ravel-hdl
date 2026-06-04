module MemoryAccumulatorSeed (
    input logic clk,
    input logic rst,
    input logic start,
    input logic [3:0] addr,
    input logic [7:0] delta,
    output logic done,
    output logic [7:0] result
);

  localparam logic [1:0] AccState_Idle = 2'd0;
  localparam logic [1:0] AccState_Read = 2'd1;
  localparam logic [1:0] AccState_Compute = 2'd2;
  localparam logic [1:0] AccState_Writeback = 2'd3;

  logic [1:0] state;
  logic [3:0] addr_reg;
  logic [7:0] delta_reg;
  logic [7:0] rdata;
  logic [7:0] acc;
  logic [7:0] out_reg;
  logic done_reg;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= AccState_Idle;
      addr_reg <= 0;
      delta_reg <= 0;
      rdata <= 0;
      acc <= 0;
      out_reg <= 0;
      done_reg <= 0;
    end else begin
      case (state)
        AccState_Idle: begin
          done_reg <= 0;
          if (start) begin
            addr_reg <= addr;
            delta_reg <= delta;
            state <= AccState_Read;
          end
        end
        AccState_Read: begin
          state <= AccState_Compute;
          rdata <= ram[addr_reg];
        end
        AccState_Compute: begin
          acc <= (rdata + delta_reg);
          state <= AccState_Writeback;
        end
        AccState_Writeback: begin
          out_reg <= acc;
          done_reg <= 1;
          state <= AccState_Idle;
          ram[addr_reg] <= acc;
        end
        default: begin
          done_reg <= 0;
          state <= AccState_Idle;
        end
      endcase
    end
  end

  assign done = done_reg;
  assign result = out_reg;
endmodule
