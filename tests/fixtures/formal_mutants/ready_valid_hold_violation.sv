module FormalMutantReadyValidHold(
    input logic valid,
    input logic ready,
    input logic [7:0] data,
    input logic [7:0] held_data
);
  always @* begin
    if (valid && !ready) begin
      assert (data == held_data);
    end
  end
endmodule
