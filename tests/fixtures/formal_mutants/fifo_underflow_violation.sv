module FormalMutantFifoUnderflow(
    input logic empty,
    input logic pop,
    input logic push
);
  always @* begin
    assert (!(empty && pop && !push));
  end
endmodule
