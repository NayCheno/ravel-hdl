`include "build/sim/ready_valid_fire.sv"

module tb;
  reg in_valid = 0;
  reg out_ready = 0;
  reg [31:0] in_data = 0;
  wire in_ready;
  wire out_valid;
  wire [31:0] out_data;
  wire in_fire;
  wire out_fire;

  ReadyValidFire dut(.*);

  task expect_bus;
    input expected_ready;
    input expected_valid;
    input expected_in_fire;
    input expected_out_fire;
    input string label;
    begin
      #1;
      if (in_ready !== expected_ready || out_valid !== expected_valid ||
          in_fire !== expected_in_fire || out_fire !== expected_out_fire) begin
        $display("FAIL: %s got ready=%0d valid=%0d in_fire=%0d out_fire=%0d",
                 label, in_ready, out_valid, in_fire, out_fire);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: ready_valid_fire simulation");

    in_valid = 0;
    out_ready = 0;
    in_data = 32'h0;
    expect_bus(0, 0, 0, 0, "idle has no fire");

    in_valid = 1;
    out_ready = 0;
    in_data = 32'h11;
    expect_bus(0, 1, 0, 0, "valid without ready does not fire");

    out_ready = 1;
    expect_bus(1, 1, 1, 1, "ready and valid fire both endpoints");

    in_valid = 0;
    out_ready = 1;
    expect_bus(1, 0, 0, 0, "ready without valid does not fire");

    if (out_data !== 32'h11) begin
      $display("FAIL: data passthrough changed unexpectedly");
      $finish;
    end
    $display("  OK: data passthrough remains combinational");

    $display("PASS: ready_valid_fire");
    $finish;
  end
endmodule
