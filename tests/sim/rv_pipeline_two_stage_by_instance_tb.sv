`include "build/sim/rv_pipeline_two_stage_by_instance.sv"

module tb;
  reg in_valid = 0;
  wire in_ready;
  reg [31:0] in_data = 0;
  wire out_valid;
  reg out_ready = 0;
  wire [31:0] out_data;

  ReadyValidPipelineTwoStage dut(.*);

  task expect_bus;
    input integer expected_in_ready;
    input integer expected_out_valid;
    input [31:0] expected_out_data;
    input string label;
    begin
      #1;
      if (in_ready !== expected_in_ready || out_valid !== expected_out_valid || out_data !== expected_out_data) begin
        $display("FAIL: %s: expected in_ready=%0d out_valid=%0d out_data=%0h, got in_ready=%0d out_valid=%0d out_data=%0h",
                 label, expected_in_ready, expected_out_valid, expected_out_data,
                 in_ready, out_valid, out_data);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: rv_pipeline_two_stage_by_instance simulation");

    in_valid = 0;
    out_ready = 0;
    in_data = 32'h0000_0000;
    expect_bus(0, 0, 32'h0000_0000, "idle backpressure propagates through both instances");

    in_valid = 1;
    out_ready = 0;
    in_data = 32'h1234_abcd;
    expect_bus(0, 1, 32'h1234_abcd, "valid/data pass through while downstream stalls");

    out_ready = 1;
    expect_bus(1, 1, 32'h1234_abcd, "ready propagates upstream through two stages");

    in_valid = 1;
    in_data = 32'hcafe_babe;
    expect_bus(1, 1, 32'hcafe_babe, "updated data reaches output through both instances");

    in_valid = 0;
    expect_bus(1, 0, 32'hcafe_babe, "valid drops while ready remains asserted");

    $display("PASS: rv_pipeline_two_stage_by_instance");
    $finish;
  end
endmodule
