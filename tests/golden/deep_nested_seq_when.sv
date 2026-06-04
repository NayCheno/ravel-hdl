module DeepNestedSeqWhen (
    input logic clk,
    input logic rst,
    input logic cond,
    input logic en,
    input logic gate,
    output logic y
);

  logic r;

  always_ff @(posedge clk) begin
    if (rst) begin
      r <= 0;
    end else begin
      if (cond) begin
        if (en) begin
          if (gate) begin
            r <= 1;
          end
        end
      end
    end
  end

  assign y = r;
endmodule
