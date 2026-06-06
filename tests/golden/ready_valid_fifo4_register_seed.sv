module ReadyValidFifo4RegisterSeed (
    input logic clk,
    input logic rst,
    input logic [7:0] in_data,
    input logic in_valid,
    input logic out_ready,
    output logic in_ready,
    output logic [7:0] out_data,
    output logic out_valid
);

  logic push;
  logic pop;
  logic [2:0] count;
  logic [1:0] write_ptr;
  logic [1:0] read_ptr;
  logic [7:0] data0;
  logic [7:0] data1;
  logic [7:0] data2;
  logic [7:0] data3;

  always_comb begin
    push = (in_valid ? ((count < 4) ? 1 : 0) : 0);
    pop = (out_ready ? ((count != 3'(0)) ? 1 : 0) : 0);
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 0;
      write_ptr <= 0;
      read_ptr <= 0;
      data0 <= 0;
      data1 <= 0;
      data2 <= 0;
      data3 <= 0;
    end else begin
      count <= (push ? (pop ? count : (count + 1)) : (pop ? (count - 1) : count));
      if (push) begin
        data0 <= ((write_ptr == 2'(0)) ? in_data : data0);
        data1 <= ((write_ptr == 2'(1)) ? in_data : data1);
        data2 <= ((write_ptr == 2) ? in_data : data2);
        data3 <= ((write_ptr == 3) ? in_data : data3);
        write_ptr <= ((write_ptr == 2'(0)) ? 1 : ((write_ptr == 2'(1)) ? 2 : ((write_ptr == 2) ? 3 : 0)));
      end
      if (pop) begin
        read_ptr <= ((read_ptr == 2'(0)) ? 1 : ((read_ptr == 2'(1)) ? 2 : ((read_ptr == 2) ? 3 : 0)));
      end
    end
  end

  assign in_ready = ((count < 4) ? 1 : 0);
  assign out_valid = ((count != 3'(0)) ? 1 : 0);
  assign out_data = ((read_ptr == 2'(0)) ? data0 : ((read_ptr == 2'(1)) ? data1 : ((read_ptr == 2) ? data2 : data3)));

  assert property (@(posedge clk) disable iff (rst) ((!(count > 4))));
  assert property (@(posedge clk) disable iff (rst) ((!((out_valid == 1) && (count == 3'(0))))));
  assert property (@(posedge clk) disable iff (rst) ((!((in_ready == 1) && (count == 4)))));
endmodule
