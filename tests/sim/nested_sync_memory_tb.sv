`include "build/sim/nested_sync_memory.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg fire = 0;
  reg gate = 0;
  reg wen = 0;
  reg [3:0] addr = 0;
  reg [31:0] wdata = 0;
  wire [31:0] rdata_out;

  NestedSyncMemory dut(.*);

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
        $display("FAIL: %s expected data=0x%0h got 0x%0h", label, expected, rdata_out);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: nested_sync_memory simulation");

    tick();
    expect_data(32'h0, "reset clears output register");

    rst = 0;
    fire = 1;
    gate = 0;
    wen = 1;
    addr = 4'h4;
    wdata = 32'h4444_1111;
    tick();
    expect_data(32'h0, "missing nested gate prevents memory access");

    gate = 1;
    tick();
    wen = 0;
    expect_data(32'hx, "nested write cycle reads previous unknown value");

    tick();
    expect_data(32'h4444_1111, "nested read returns stored word");

    fire = 0;
    tick();
    expect_data(32'h4444_1111, "output holds when outer fire is low");

    $display("PASS: nested_sync_memory");
    $finish;
  end
endmodule
