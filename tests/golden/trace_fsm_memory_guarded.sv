module FsmMemoryGuarded (
    input logic clk,
    input logic rst,
    input logic fire,
    input logic wen,
    input logic [3:0] addr,
    input logic [7:0] wdata,
    output logic [7:0] y
);


  // ── RavelHDL Trace Map ──
  // ravel: intent_id=0 kind=Module line=1 name=FsmMemoryGuarded
  // ravel: intent_id=1 kind=Port line=2 name=clk
  // ravel: intent_id=2 kind=Port line=3 name=rst
  // ravel: intent_id=3 kind=Port line=4 name=fire
  // ravel: intent_id=4 kind=Port line=5 name=wen
  // ravel: intent_id=5 kind=Port line=6 name=addr
  // ravel: intent_id=6 kind=Port line=7 name=wdata
  // ravel: intent_id=7 kind=Port line=8 name=y
  // ravel: intent_id=8 kind=Enum line=10 name=State
  // ravel: intent_id=9 kind=Reg line=15 name=state
  // ravel: intent_id=10 kind=Reg line=16 name=rdata
  // ravel: intent_id=11 kind=Memory line=17 name=ram
  // ravel: intent_id=12 kind=SeqBlock line=19 name=seq_block
  // ravel: intent_id=13 kind=SeqMatch line=20 name=match_state
  // ravel: intent_id=14 kind=MatchArm line=21 name=arm_Idle
  // ravel: intent_id=15 kind=SeqAssign line=22 name=seq_assign_state
  // ravel: intent_id=16 kind=SeqWhen line=23 name=when_fire
  // ravel: intent_id=17 kind=MemoryWrite line=24 name=write_ram[addr]
  // ravel: intent_id=18 kind=MatchArm line=27 name=arm_Busy
  // ravel: intent_id=19 kind=SeqAssign line=28 name=seq_assign_state
  // ravel: intent_id=20 kind=SeqWhen line=29 name=when_fire
  // ravel: intent_id=21 kind=MemoryRead line=30 name=read_ram[addr]->rdata
  // ravel: intent_id=22 kind=Drive line=36 name=drive_y
  // ── end trace map ──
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
          if (fire) begin
            if (wen) begin
              ram[addr] <= wdata;
            end
          end
        end
        State_Busy: begin
          state <= State_Idle;
          if (fire) begin
            rdata <= ram[addr];
          end
        end
      endcase
    end
  end

  assign y = rdata;
endmodule
