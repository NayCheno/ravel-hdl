module Counter (
    input logic clk,
    input logic rst,
    input logic en,
    output logic [7:0] value
);

  logic [7:0] count;

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 0;
    end else begin
      count <= (en ? (count + 1) : count);
    end
  end

  assign value = count;
endmodule
