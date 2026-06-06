module tb;
  localparam integer DEPTH = `FIFO_DEPTH;

  reg clk = 0;
  reg rst = 1;
  reg in_valid = 0;
  reg [31:0] in_data = 0;
  reg out_ready = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  `FIFO_MODULE dut(.*);

  reg [31:0] expected [0:255];
  reg [31:0] rng = `FIFO_SEED;
  integer head = 0;
  integer tail = 0;
  integer occupancy = 0;
  integer cycles = 0;
  integer i = 0;
  integer do_push = 0;
  integer do_pop = 0;
  reg [31:0] value = 0;

  always #5 clk = ~clk;

  function [31:0] next_rand;
    begin
      rng = (rng * 32'd1103515245) + 32'd12345;
      next_rand = rng;
    end
  endfunction

  task fail;
    input string message;
    begin
      $display("FAIL: %s", message);
      $finish;
    end
  endtask

  task check_ports;
    input integer expected_occupancy;
    reg expected_in_ready;
    reg expected_out_valid;
    begin
      expected_in_ready = expected_occupancy < DEPTH ? 1'b1 : 1'b0;
      expected_out_valid = expected_occupancy != 0 ? 1'b1 : 1'b0;
      if (in_ready !== expected_in_ready) begin
        $display(
          "FAIL: in_ready mismatch at occupancy=%0d expected=%0d got=%0d",
          expected_occupancy,
          expected_in_ready,
          in_ready
        );
        $finish;
      end
      if (out_valid !== expected_out_valid) begin
        $display(
          "FAIL: out_valid mismatch at occupancy=%0d expected=%0d got=%0d",
          expected_occupancy,
          expected_out_valid,
          out_valid
        );
        $finish;
      end
    end
  endtask

  task cycle_fifo;
    input integer push;
    input integer pop;
    input [31:0] pushed_value;
    reg [31:0] expected_value;
    begin
      if (push && occupancy >= DEPTH) begin
        fail("model attempted push while full");
      end
      if (pop && occupancy <= 0) begin
        fail("model attempted pop while empty");
      end

      in_valid = push ? 1'b1 : 1'b0;
      in_data = pushed_value;
      out_ready = pop ? 1'b1 : 1'b0;
      #1;
      check_ports(occupancy);

      @(posedge clk);
      #1;
      cycles = cycles + 1;

      if (pop) begin
        expected_value = expected[head];
        if (out_data !== expected_value) begin
          $display(
            "FAIL: pop order mismatch expected=0x%0h got=0x%0h occupancy=%0d",
            expected_value,
            out_data,
            occupancy
          );
          $finish;
        end
        head = (head + 1) % DEPTH;
        occupancy = occupancy - 1;
      end

      if (push) begin
        expected[tail] = pushed_value;
        tail = (tail + 1) % DEPTH;
        occupancy = occupancy + 1;
      end

      in_valid = 1'b0;
      out_ready = 1'b0;
      #1;
    end
  endtask

  initial begin
    $display("TEST: %s randomized FIFO depth evidence", `FIFO_NAME);

    repeat (2) @(posedge clk);
    #1 rst = 1'b0;
    @(posedge clk);
    #1;
    check_ports(0);
    $display("  OK: reset leaves FIFO empty");

    for (i = 0; i < DEPTH; i = i + 1) begin
      cycle_fifo(1, 0, 32'h1000_0000 + i);
    end
    check_ports(DEPTH);
    $display("  OK: depth fill reached full at %0d entries", DEPTH);

    while (occupancy > 0) begin
      cycle_fifo(0, 1, 32'h0);
    end
    check_ports(0);
    $display("  OK: deterministic drain preserved order");

    for (i = 0; i < 96; i = i + 1) begin
      value = 32'hCAFE_0000 ^ next_rand() ^ i;
      do_push = ((next_rand() & 32'h3) != 0 || occupancy == 0) && occupancy < DEPTH;
      do_pop = ((next_rand() & 32'h1) != 0) && occupancy > 0;
      cycle_fifo(do_push, do_pop, value);
    end

    while (occupancy > 0) begin
      cycle_fifo(0, 1, 32'h0);
    end
    check_ports(0);
    $display("  OK: randomized push/pop stream preserved order over %0d cycles", cycles);

    $display("PASS: %s", `FIFO_NAME);
    $finish;
  end
endmodule
