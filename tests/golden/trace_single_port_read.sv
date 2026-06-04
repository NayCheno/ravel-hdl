module SinglePortRead (
    input logic clk,
    input logic rst,
    input logic [3:0] addr,
    output logic [7:0] data
);


  // ── RavelHDL Trace Map ──
  // ravel: intent_id=0 kind=Module line=1 name=SinglePortRead
  // ravel: intent_id=1 kind=Port line=2 name=clk
  // ravel: intent_id=2 kind=Port line=3 name=rst
  // ravel: intent_id=3 kind=Port line=4 name=addr
  // ravel: intent_id=4 kind=Port line=5 name=data
  // ravel: intent_id=5 kind=Reg line=9 name=rdata
  // ravel: intent_id=6 kind=Memory line=7 name=ram
  // ravel: intent_id=7 kind=SeqBlock line=11 name=seq_block
  // ravel: intent_id=8 kind=MemoryRead line=12 name=read_ram[addr]->rdata
  // ravel: intent_id=9 kind=Drive line=15 name=drive_data
  // ── end trace map ──
  logic [7:0] rdata;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata <= 0;
    end else begin
      rdata <= ram[addr];
    end
  end

  assign data = rdata;
endmodule
