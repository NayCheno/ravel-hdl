`include "build/sim/fifo_wrapper.sv"

module tb;
  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  FifoWrapper dut(.*);

  always #5 clk = ~clk;

  task push;
    input [31:0] val;
    begin
      in_valid = 1;
      in_data = val;
      @(posedge clk); #1;
      in_valid = 0;
      $display("  OK: pushed 0x%0h through wrapper", val);
    end
  endtask

  task pop_expect;
    input [31:0] expected;
    input string label;
    begin
      out_ready = 1;
      @(posedge clk); #1;
      out_ready = 0;
      if (out_data !== expected) begin
        $display("FAIL: %s expected out_data=0x%0h got 0x%0h", label, expected, out_data);
        $finish;
      end
      $display("  OK: %s -> 0x%0h", label, out_data);
    end
  endtask

  initial begin
    $display("TEST: fifo_wrapper simulation");

    @(posedge clk); #1;
    rst = 0;
    @(posedge clk); #1;

    if (in_ready !== 1 || out_valid !== 0) begin
      $display("FAIL: wrapper should expose empty FIFO after reset");
      $finish;
    end
    $display("  OK: wrapper exposes empty FIFO after reset");

    push(32'h11);
    push(32'h22);
    push(32'h33);
    push(32'h44);

    if (in_ready !== 0 || out_valid !== 1) begin
      $display("FAIL: wrapper should expose full/not-empty FIFO after four pushes");
      $finish;
    end
    $display("  OK: wrapper forwards full/not-empty status");

    pop_expect(32'h11, "wrapped pop[0]");
    pop_expect(32'h22, "wrapped pop[1]");
    pop_expect(32'h33, "wrapped pop[2]");
    pop_expect(32'h44, "wrapped pop[3]");

    if (out_valid !== 0) begin
      $display("FAIL: wrapper should expose empty FIFO after drain");
      $finish;
    end
    $display("  OK: wrapper drains child FIFO in order");

    $display("PASS: fifo_wrapper");
    $finish;
  end
endmodule
