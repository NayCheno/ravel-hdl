`include "build/sim/ready_valid_register_slice.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 1;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  ReadyValidRegisterSlice dut(.*);

  always #5 clk = ~clk;

  initial begin
    $display("TEST: ready_valid_register_slice simulation");

    // --- Reset ---
    @(posedge clk); #1; rst = 0;
    @(posedge clk); #1;

    // --- Check reset state ---
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 after reset");
      $finish;
    end
    if (in_ready !== 1) begin
      $display("FAIL: in_ready should be 1 after reset");
      $finish;
    end
    $display("  OK: reset state (out_valid=0, in_ready=1)");

    // --- Push a value ---
    @(posedge clk); #1;
    in_valid = 1;
    in_data = 32'h42;
    @(posedge clk); #1;
    in_valid = 0;
    if (out_valid !== 1 || out_data !== 32'h42) begin
      $display("FAIL: expected out_valid=1 out_data=0x42, got out_valid=%0d out_data=0x%0h",
               out_valid, out_data);
      $finish;
    end
    $display("  OK: pushed 0x42, out_valid=1 out_data=0x42");
    if (in_ready !== 1) begin
      $display("FAIL: in_ready should be 1 when full and out_ready=1");
      $finish;
    end
    $display("  OK: in_ready=1 (out_ready=1)");

    // --- Stall test ---
    out_ready = 0;
    #1;
    if (in_ready !== 0) begin
      $display("FAIL: in_ready should be 0 when full and out_ready=0");
      $finish;
    end
    $display("  OK: in_ready=0 when out_ready=0 (full)");
    @(posedge clk); #1;
    if (out_valid !== 1 || out_data !== 32'h42) begin
      $display("FAIL: data should hold during stall");
      $finish;
    end
    $display("  OK: data holds during stall (cycle 1)");
    @(posedge clk); #1;
    if (out_valid !== 1 || out_data !== 32'h42) begin
      $display("FAIL: data should hold during stall");
      $finish;
    end
    $display("  OK: data holds during stall (cycle 2)");

    // Release backpressure; downstream consumes, slice empties.
    out_ready = 1;
    @(posedge clk); #1;
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 after downstream consumes");
      $finish;
    end
    $display("  OK: out_valid=0 after backpressure released");
    if (in_ready !== 1) begin
      $display("FAIL: in_ready should be 1 when empty");
      $finish;
    end
    $display("  OK: in_ready=1 (empty)");

    // --- Push second value ---
    @(posedge clk); #1;
    in_valid = 1;
    in_data = 32'hDEADBEEF;
    @(posedge clk); #1;
    in_valid = 0;
    if (out_valid !== 1 || out_data !== 32'hDEADBEEF) begin
      $display("FAIL: expected out_valid=1 out_data=0xDEADBEEF, got out_valid=%0d out_data=0x%0h",
               out_valid, out_data);
      $finish;
    end
    $display("  OK: pushed 0xDEADBEEF, out_valid=1 out_data=0xDEADBEEF");

    // --- Reset check ---
    rst = 1;
    @(posedge clk); #1;
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 during reset");
      $finish;
    end
    $display("  OK: out_valid=0 during reset");
    rst = 0;
    @(posedge clk); #1;
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 after reset release");
      $finish;
    end
    if (in_ready !== 1) begin
      $display("FAIL: in_ready should be 1 after reset");
      $finish;
    end
    $display("  OK: reset clears state (out_valid=0, in_ready=1)");

    $display("PASS: ready_valid_register_slice");
    $finish;
  end
endmodule
