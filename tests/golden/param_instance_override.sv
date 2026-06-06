module ParamThreshold (
    input logic [7:0] value,
    output logic high
);

  parameter logic [7:0] LIMIT = 8;

  assign high = (value > LIMIT);
endmodule

module ParamOverrideTop (
    input logic [7:0] value,
    output logic high
);

  ParamThreshold #(
    .LIMIT(4)
  ) threshold0 (
    .value(value),
    .high(high)
  );

endmodule
