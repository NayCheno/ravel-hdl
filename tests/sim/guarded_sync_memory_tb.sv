`include "build/sim/guarded_sync_memory.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg fire = 0;
  reg wen = 0;
  reg [3:0] addr = 0;
  reg [31:0] wdata = 0;
  wire [31:0] rdata_out;

  GuardedSyncMemory dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_data;
    input [31:0] expected;
    input string label;
    begin
      if (rdata_out !== expected) begin
        $display("FAIL: %s expected rdata=0x%0h got 0x%0h", label, expected, rdata_out);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: guarded_sync_memory simulation");

    tick();
    expect_data(32'h0, "reset clears output register");

    rst = 0;
    fire = 0;
    wen = 1;
    addr = 4'h2;
    wdata = 32'h1111_2222;
    tick();
    expect_data(32'h0, "no fire leaves memory and output unchanged");

    fire = 1;
    tick();
    fire = 0;
    wen = 0;
    expect_data(32'hx, "guarded write cycle reads previous unknown data");

    fire = 1;
    tick();
    fire = 0;
    expect_data(32'h1111_2222, "guarded read returns stored word");

    fire = 1;
    wen = 1;
    addr = 4'h3;
    wdata = 32'h3333_4444;
    tick();
    fire = 0;
    wen = 0;
    tick();
    fire = 1;
    tick();
    fire = 0;
    expect_data(32'h3333_4444, "second guarded address stores independently");

    $display("PASS: guarded_sync_memory");
    $finish;
  end
endmodule
