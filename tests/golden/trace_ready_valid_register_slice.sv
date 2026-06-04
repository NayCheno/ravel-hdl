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


  // ── RavelHDL Trace Map ──
  // ravel: intent_id=0 kind=Module line=1 name=ReadyValidRegisterSlice
  // ravel: intent_id=1 kind=Port line=2 name=clk
  // ravel: intent_id=2 kind=Port line=3 name=rst
  // ravel: intent_id=3 kind=Stream line=4 name=in
  // ravel: intent_id=4 kind=Stream line=5 name=out
  // ravel: intent_id=5 kind=Reg line=7 name=full
  // ravel: intent_id=6 kind=Reg line=8 name=data_q
  // ravel: intent_id=7 kind=Wire line=10 name=push
  // ravel: intent_id=8 kind=Wire line=11 name=pop
  // ravel: intent_id=9 kind=CombBlock line=13 name=comb_block
  // ravel: intent_id=10 kind=CombAssign line=14 name=comb_assign_push
  // ravel: intent_id=11 kind=CombAssign line=15 name=comb_assign_pop
  // ravel: intent_id=12 kind=SeqBlock line=18 name=seq_block
  // ravel: intent_id=13 kind=SeqAssign line=19 name=seq_assign_full
  // ravel: intent_id=14 kind=SeqAssign line=20 name=seq_assign_data_q
  // ravel: intent_id=15 kind=Drive line=23 name=drive_in.ready
  // ravel: intent_id=16 kind=Drive line=24 name=drive_out.valid
  // ravel: intent_id=17 kind=Drive line=25 name=drive_out.data
  // ravel: intent_id=18 kind=Assertion line=29 name=assert
  // ravel: intent_id=19 kind=Assertion line=30 name=assert
  // ── end trace map ──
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
