`default_nettype none

// Expected passing seed for the generated memory latency monitor.
module memory_latency_pass (
  input logic clk,
  input logic rst
);
  logic read_en;
  logic [1:0] read_addr;
  logic [7:0] read_data;
  logic write_en;
  logic [1:0] write_addr;
  logic [7:0] write_data;
  int step;

  ravel_memory_latency_monitor #(
    .DATA_WIDTH(8),
    .ADDR_WIDTH(2),
    .DEPTH(4)
  ) monitor_i (
    .clk(clk),
    .rst(rst),
    .read_en(read_en),
    .read_addr(read_addr),
    .read_data(read_data),
    .write_en(write_en),
    .write_addr(write_addr),
    .write_data(write_data)
  );

  always_comb begin
    read_en = 1'b0;
    read_addr = 2'd0;
    read_data = 8'h00;
    write_en = 1'b0;
    write_addr = 2'd0;
    write_data = 8'h00;

    case (step)
      0: begin
        write_en = 1'b1;
        write_addr = 2'd1;
        write_data = 8'h3c;
      end
      2: begin
        read_en = 1'b1;
        read_addr = 2'd1;
      end
      3: begin
        read_data = 8'h3c;
      end
      4: begin
        write_en = 1'b1;
        write_addr = 2'd2;
        write_data = 8'ha5;
      end
      5: begin
        read_en = 1'b1;
        read_addr = 2'd2;
      end
      6: begin
        read_data = 8'ha5;
      end
      default: begin
      end
    endcase
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      step <= 0;
    end else begin
      step <= step + 1;
    end
  end
endmodule

`default_nettype wire
