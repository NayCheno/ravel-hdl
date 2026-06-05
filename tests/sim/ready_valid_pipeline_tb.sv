`include "build/sim/ready_valid_pipeline.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 1;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  ReadyValidPipeline dut(.*);

  always #5 clk = ~clk;

  task assert_output;
    input integer valid_expected;
    input [31:0] data_expected;
    input string msg;
    begin
      if (out_valid !== valid_expected || out_data !== data_expected) begin
        $display("FAIL: %s: expected valid=%0d data=0x%0h, got valid=%0d data=0x%0h",
                 msg, valid_expected, data_expected, out_valid, out_data);
        $finish;
      end else begin
        $display("  OK: %s", msg);
      end
    end
  endtask

  initial begin
    $display("TEST: ready_valid_pipeline simulation");

    // --- Reset phase ---
    @(posedge clk); #1; rst = 0;
    @(posedge clk); #1;
    assert_output(0, 0, "out_valid=0 after reset");

    // --- Scenario 1: send 4 consecutive valid inputs ---
    $display("--- Scenario 1: 4 consecutive pushes ---");
    @(posedge clk); #1;
    in_valid = 1;
    in_data = 32'hA0;
    @(posedge clk); #1;
    in_data = 32'hA1;
    @(posedge clk); #1;
    in_data = 32'hA2;
    @(posedge clk); #1;
    in_data = 32'hA3;
    @(posedge clk); #1;
    in_valid = 0;
    assert_output(1, 32'hA3, "4th push (0xA3) on output");

    // --- Scenario 2: stall check ---
    $display("--- Scenario 2: stall check ---");
    @(posedge clk); #1;
    in_valid = 1;
    in_data = 32'hB0;
    @(posedge clk); #1;
    in_valid = 0;
    assert_output(1, 32'hB0, "push 0xB0 on output");

    // Deassert out_ready; data should hold.
    out_ready = 0;
    @(posedge clk); #1;
    assert_output(1, 32'hB0, "stall cycle 1: data holds");
    @(posedge clk); #1;
    assert_output(1, 32'hB0, "stall cycle 2: data holds");

    // Reassert out_ready; valid_reg clears (downstream consumes).
    out_ready = 1;
    @(posedge clk); #1;
    assert_output(0, 32'hB0, "stall released: valid clears");

    // Verify pipeline can accept new data after stall.
    @(posedge clk); #1;
    in_valid = 1;
    in_data = 32'hB1;
    @(posedge clk); #1;
    in_valid = 0;
    assert_output(1, 32'hB1, "post-stall push 0xB1 on output");

    // --- Scenario 3: reset check ---
    $display("--- Scenario 3: reset check ---");
    rst = 1;
    @(posedge clk); #1;
    assert_output(0, 0, "out_valid=0 during reset (regs cleared)");
    rst = 0;
    @(posedge clk); #1;
    assert_output(0, 0, "out_valid=0 after reset release");

    $display("PASS: ready_valid_pipeline");
    $finish;
  end
endmodule
