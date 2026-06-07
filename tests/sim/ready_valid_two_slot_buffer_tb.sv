`include "build/sim/ready_valid_two_slot_buffer.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  ReadyValidTwoSlotBuffer dut(.*);

  always #5 clk = ~clk;

  task push;
    input [31:0] val;
    begin
      in_valid = 1;
      in_data = val;
      @(posedge clk); #1;
      in_valid = 0;
      $display("  OK: pushed 0x%0h", val);
    end
  endtask

  task pop_expect;
    input [31:0] expected;
    input string label;
    begin
      out_ready = 1;
      #1;
      if (out_valid !== 1 || out_data !== expected) begin
        $display("FAIL: %s expected pre-pop out_data=0x%0h got valid=%0d data=0x%0h",
                 label, expected, out_valid, out_data);
        $finish;
      end
      @(posedge clk); #1;
      out_ready = 0;
      $display("  OK: %s -> 0x%0h", label, expected);
    end
  endtask

  initial begin
    $display("TEST: ready_valid_two_slot_buffer simulation");

    @(posedge clk); #1;
    rst = 0;
    @(posedge clk); #1;

    if (in_ready !== 1 || out_valid !== 0) begin
      $display("FAIL: two-slot buffer should be empty after reset");
      $finish;
    end
    $display("  OK: empty after reset");

    push(32'h10);
    if (in_ready !== 1 || out_valid !== 1 || out_data !== 32'h10) begin
      $display("FAIL: one entry should be visible with capacity remaining");
      $finish;
    end
    $display("  OK: one entry visible");

    push(32'h20);
    if (in_ready !== 0 || out_valid !== 1 || out_data !== 32'h10) begin
      $display("FAIL: two entries should fill buffer and preserve first data");
      $finish;
    end
    $display("  OK: buffer full at two entries");

    in_valid = 1;
    in_data = 32'h30;
    out_ready = 1;
    @(posedge clk); #1;
    in_valid = 0;
    out_ready = 0;
    if (out_data !== 32'h20 || out_valid !== 1) begin
      $display("FAIL: simultaneous push/pop while full should advance to second entry");
      $finish;
    end
    $display("  OK: simultaneous full push/pop keeps occupancy and advances data");

    pop_expect(32'h20, "pop remaining old entry");
    pop_expect(32'h30, "pop simultaneous-push entry");

    if (out_valid !== 0 || in_ready !== 1) begin
      $display("FAIL: two-slot buffer should be empty after drain");
      $finish;
    end
    $display("  OK: drained two-slot buffer");

    $display("PASS: ready_valid_two_slot_buffer");
    $finish;
  end
endmodule
