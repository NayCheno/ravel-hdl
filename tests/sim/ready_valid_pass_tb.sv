`include "build/sim/ready_valid_pass.sv"

module tb;
  reg in_valid = 0;
  reg out_ready = 0;
  reg [31:0] in_data = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;

  ReadyValidPass dut(.*);

  task expect_bus;
    input expected_in_ready;
    input expected_out_valid;
    input [31:0] expected_out_data;
    input string label;
    begin
      #1;
      if (in_ready !== expected_in_ready || out_valid !== expected_out_valid || out_data !== expected_out_data) begin
        $display("FAIL: %s expected ready=%0d valid=%0d data=0x%0h got ready=%0d valid=%0d data=0x%0h",
                 label, expected_in_ready, expected_out_valid, expected_out_data,
                 in_ready, out_valid, out_data);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: ready_valid_pass simulation");

    in_valid = 0;
    out_ready = 0;
    in_data = 32'h0;
    expect_bus(0, 0, 32'h0, "idle backpressure and invalid propagate");

    in_valid = 1;
    out_ready = 0;
    in_data = 32'h1234_5678;
    expect_bus(0, 1, 32'h1234_5678, "valid and data pass through under stall");

    out_ready = 1;
    expect_bus(1, 1, 32'h1234_5678, "ready propagates upstream");

    in_valid = 0;
    in_data = 32'hdead_beef;
    expect_bus(1, 0, 32'hdead_beef, "data remains combinational while valid drops");

    $display("PASS: ready_valid_pass");
    $finish;
  end
endmodule
