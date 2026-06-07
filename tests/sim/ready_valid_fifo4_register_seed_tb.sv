`include "build/sim/ready_valid_fifo4_register_seed.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg [7:0] in_data = 0;
  reg in_valid = 0;
  reg out_ready = 0;
  wire in_ready;
  wire [7:0] out_data;
  wire out_valid;

  ReadyValidFifo4RegisterSeed dut(.*);

  always #5 clk = ~clk;

  task push;
    input [7:0] val;
    begin
      in_valid = 1;
      in_data = val;
      @(posedge clk); #1;
      in_valid = 0;
      $display("  OK: pushed 0x%0h", val);
    end
  endtask

  task pop_expect;
    input [7:0] expected;
    input string label;
    begin
      out_ready = 1;
      #1;
      if (out_valid !== 1 || out_data !== expected) begin
        $display("FAIL: %s expected pre-pop data=0x%0h got valid=%0d data=0x%0h",
                 label, expected, out_valid, out_data);
        $finish;
      end
      @(posedge clk); #1;
      out_ready = 0;
      $display("  OK: %s -> 0x%0h", label, expected);
    end
  endtask

  initial begin
    $display("TEST: ready_valid_fifo4_register_seed simulation");

    @(posedge clk); #1;
    rst = 0;
    @(posedge clk); #1;

    if (in_ready !== 1 || out_valid !== 0) begin
      $display("FAIL: fifo4 should be empty after reset");
      $finish;
    end
    $display("  OK: fifo4 empty after reset");

    push(8'h10);
    push(8'h20);
    push(8'h30);
    push(8'h40);

    if (in_ready !== 0 || out_valid !== 1 || out_data !== 8'h10) begin
      $display("FAIL: fifo4 should be full with first element visible");
      $finish;
    end
    $display("  OK: fifo4 full at four entries");

    pop_expect(8'h10, "fifo4 pop[0]");
    pop_expect(8'h20, "fifo4 pop[1]");

    push(8'h50);
    push(8'h60);
    if (in_ready !== 0 || out_data !== 8'h30) begin
      $display("FAIL: fifo4 wraparound pushes should refill capacity and preserve order");
      $finish;
    end
    $display("  OK: fifo4 wraparound refill preserves next element");

    pop_expect(8'h30, "fifo4 pop[2]");
    pop_expect(8'h40, "fifo4 pop[3]");
    pop_expect(8'h50, "fifo4 pop[4]");
    pop_expect(8'h60, "fifo4 pop[5]");

    if (out_valid !== 0 || in_ready !== 1) begin
      $display("FAIL: fifo4 should be empty after drain");
      $finish;
    end
    $display("  OK: fifo4 drains wrapped data in order");

    $display("PASS: ready_valid_fifo4_register_seed");
    $finish;
  end
endmodule
