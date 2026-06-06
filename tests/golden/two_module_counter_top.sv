module CounterCore (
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

module CounterTop (
    input logic clk,
    input logic rst,
    input logic en,
    output logic [7:0] value
);

  CounterCore core0 (
    .clk(clk),
    .rst(rst),
    .en(en),
    .value(value)
  );

endmodule
