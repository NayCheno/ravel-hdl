module FormalMutantArbiterMutualExclusion(
    input logic grant0,
    input logic grant1
);
  always @* begin
    assert (!(grant0 && grant1));
  end
endmodule
