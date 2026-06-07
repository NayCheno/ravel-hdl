`include "build/sim/param_instance_override.sv"

module tb;
  reg [7:0] value = 0;
  wire high;

  ParamOverrideTop dut(.*);

  task expect_high;
    input [7:0] stimulus;
    input expected;
    input string label;
    begin
      value = stimulus;
      #1;
      if (high !== expected) begin
        $display("FAIL: %s: value=%0d expected high=%0d got high=%0d", label, stimulus, expected, high);
        $finish;
      end
      $display("  OK: %s", label);
    end
  endtask

  initial begin
    $display("TEST: param_instance_override simulation");

    expect_high(8'd4, 1'b0, "override LIMIT=4 is strict greater-than threshold");
    expect_high(8'd5, 1'b1, "value above override threshold asserts high");
    expect_high(8'd8, 1'b1, "override replaces child default LIMIT=8");

    $display("PASS: param_instance_override");
    $finish;
  end
endmodule
