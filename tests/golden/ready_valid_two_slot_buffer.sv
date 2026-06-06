module ReadyValidTwoSlotBuffer (
    input logic clk,
    input logic rst,
    input logic in_valid,
    output logic in_ready,
    input logic [31:0] in_data,
    output logic out_valid,
    input logic out_ready,
    output logic [31:0] out_data
);

  logic push;
  logic pop;
  logic [1:0] count;
  logic [31:0] data0;
  logic [31:0] data1;

  always_comb begin
    push = (in_valid ? in_ready : 0);
    pop = (out_valid ? out_ready : 0);
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 0;
      data0 <= 0;
      data1 <= 0;
    end else begin
      count <= (push ? (pop ? count : (count + 1)) : (pop ? (count - 1) : count));
      data0 <= (pop ? ((count == 2) ? data1 : (push ? in_data : data0)) : ((push && (count == 2'(0))) ? in_data : data0));
      data1 <= (push ? ((count == 2) ? (pop ? in_data : data1) : ((count == 2'(1)) ? in_data : data1)) : data1);
    end
  end

  assign in_ready = ((count == 2) ? out_ready : 1);
  assign out_valid = (count != 2'(0));
  assign out_data = data0;
endmodule
