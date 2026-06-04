module ReadyValidRegisterSlice (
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
  logic full;
  logic [31:0] data_q;

  always_comb begin
    push = (in_valid ? in_ready : 0);
    pop = (out_valid ? out_ready : 0);
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      full <= 0;
      data_q <= 0;
    end else begin
      full <= (push ? 1 : (pop ? 0 : full));
      data_q <= (push ? in_data : data_q);
    end
  end

  assign in_ready = (full ? out_ready : 1);
  assign out_valid = full;
  assign out_data = data_q;

  assert property (@(posedge clk) disable iff (rst) (((out_valid == full) && (in_ready == (full ? out_ready : 1)))));
  assert property (@(posedge clk) disable iff (rst) ((out_data == data_q)));
endmodule
