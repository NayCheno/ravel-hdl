module Counter (
    input logic clk,
    input logic rst,
    input logic en,
    output logic [7:0] value
);


  // ── RavelHDL Trace Map ──
  // ravel: intent_id=0 kind=Module line=1 name=Counter
  // ravel: intent_id=1 kind=Port line=2 name=clk
  // ravel: intent_id=2 kind=Port line=3 name=rst
  // ravel: intent_id=3 kind=Port line=4 name=en
  // ravel: intent_id=4 kind=Port line=5 name=value
  // ravel: intent_id=5 kind=Reg line=7 name=count
  // ravel: intent_id=6 kind=SeqBlock line=9 name=seq_block
  // ravel: intent_id=7 kind=SeqAssign line=10 name=seq_assign_count
  // ravel: intent_id=8 kind=Drive line=13 name=drive_value
  // ── end trace map ──
  logic [7:0] count;

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 0;
    end else begin
      count <= (en ? (count + 1) : count);
    end
  end

  assign value = count;
endmodule
