`include "build/sim/ready_valid_when.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg out_ready = 0;
  reg [31:0] in_data = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;
  wire fired;

  ReadyValidWhen dut(.*);

  always #5 clk = ~clk;

  task tick;
    begin
      @(posedge clk); #1;
    end
  endtask

  task expect_fired;
    input expected;
    input string label;
    begin
      if (fired !== expected) begin
        $display("FAIL: %s expected fired=%0d got %0d", label, expected, fired);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: ready_valid_when simulation");

    tick();
    expect_fired(0, "reset clears fired state");
    rst = 0;

    in_valid = 1;
    out_ready = 0;
    in_data = 32'h1111_0000;
    tick();
    expect_fired(0, "valid without ready does not trigger when guard");

    out_ready = 1;
    tick();
    expect_fired(1, "ready-valid fire sets state through when guard");

    in_valid = 0;
    out_ready = 0;
    tick();
    expect_fired(1, "fired state holds after guard no longer fires");

    if (in_ready !== 0 || out_valid !== 0 || out_data !== 32'h1111_0000) begin
      $display("FAIL: flattened stream fields do not match passthrough expectations");
      $finish;
    end
    $display("  OK: flattened stream fields remain wired through");

    $display("PASS: ready_valid_when");
    $finish;
  end
endmodule
