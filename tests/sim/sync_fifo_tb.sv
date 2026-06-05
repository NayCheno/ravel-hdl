`include "build/sim/sync_fifo.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  SyncFifo dut(.*);

  always #5 clk = ~clk;

  task push;
    input [31:0] val;
    begin
      in_valid = 1;
      in_data = val;
      @(posedge clk); #1;
      in_valid = 0;
      $display("  pushed data=0x%0h", val);
    end
  endtask

  task pop_expect;
    input [31:0] expected;
    input string label;
    begin
      out_ready = 1;
      @(posedge clk); #1;
      // Check data before deasserting out_ready; out_valid may drop
      // on the last pop when count reaches 0 immediately.
      if (out_data !== expected) begin
        $display("FAIL: %s: expected out_data=0x%0h, got 0x%0h",
                 label, expected, out_data);
        $finish;
      end
      out_ready = 0;
      $display("  OK: %s -> 0x%0h", label, out_data);
    end
  endtask

  initial begin
    $display("TEST: sync_fifo simulation");

    // --- Reset ---
    @(posedge clk); #1; rst = 0;
    @(posedge clk); #1;

    // --- Scenario 1: Push 4 values, check full ---
    $display("--- Scenario 1: push 4 values, check full ---");
    if (in_ready !== 1) begin
      $display("FAIL: in_ready should be 1 when empty");
      $finish;
    end
    $display("  OK: in_ready=1 when empty");

    push(32'h10);
    push(32'h20);
    push(32'h30);
    push(32'h40);

    // After 4 pushes, FIFO should be full
    if (in_ready !== 0) begin
      $display("FAIL: in_ready should be 0 when full, got %0d", in_ready);
      $finish;
    end
    $display("  OK: in_ready=0 when full (depth=4)");
    if (out_valid !== 1) begin
      $display("FAIL: out_valid should be 1 when not empty");
      $finish;
    end
    $display("  OK: out_valid=1 (not empty)");

    // --- Scenario 2: Pop 4 values, check data order ---
    $display("--- Scenario 2: pop 4 values, check order ---");
    // First 3 pops: FIFO still has data, out_valid=1
    pop_expect(32'h10, "pop[0]");
    pop_expect(32'h20, "pop[1]");
    pop_expect(32'h30, "pop[2]");

    // 4th pop empties the FIFO; out_valid drops to 0 on the same cycle,
    // but out_data holds the last-read value.
    out_ready = 1;
    @(posedge clk); #1;
    out_ready = 0;
    if (out_data !== 32'h40) begin
      $display("FAIL: pop[3]: expected out_data=0x40, got 0x%0h", out_data);
      $finish;
    end
    $display("  OK: pop[3] -> 0x%0h", out_data);
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 after popping all, got %0d", out_valid);
      $finish;
    end
    $display("  OK: out_valid=0 after popping all");
    // --- Scenario 3: Simultaneous push/pop ---
    $display("--- Scenario 3: simultaneous push/pop ---");
    push(32'hA0);
    push(32'hB0);

    // Simultaneously push and pop
    in_valid = 1;
    in_data = 32'hC0;
    out_ready = 1;
    @(posedge clk); #1;
    in_valid = 0;
    out_ready = 0;

    // Count should be unchanged (2 before, +1 push, -1 pop = 2)
    if (out_valid !== 1) begin
      $display("FAIL: out_valid should be 1 after simultaneous push/pop");
      $finish;
    end
    $display("  OK: out_valid=1 after simultaneous push/pop (count unchanged)");

    // Drain remaining: first entry (B0) with out_valid=1, last entry (C0) empties FIFO.
    pop_expect(32'hB0, "drain[0]");
    out_ready = 1;
    @(posedge clk); #1;
    out_ready = 0;
    if (out_data !== 32'hC0) begin
      $display("FAIL: drain[1]: expected out_data=0xC0, got 0x%0h", out_data);
      $finish;
    end
    $display("  OK: drain[1] -> 0x%0h", out_data);
    if (out_valid !== 0) begin
      $display("FAIL: out_valid should be 0 after draining");
      $finish;
    end
    $display("  OK: FIFO empty after drain");

    // --- Scenario 4: Reset check ---
    $display("--- Scenario 4: reset check ---");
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
    $display("  OK: empty after reset (out_valid=0, in_ready=1)");

    $display("PASS: sync_fifo");
    $finish;
  end
endmodule
