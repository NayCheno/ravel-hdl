export const REQUEST_SCHEMA = "ravel.pi.request.v1";
export const RESPONSE_SCHEMA = "ravel.pi.response.v1";

export function validateRequest(payload) {
  const errors = [];
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return ["request must be a JSON object"];
  }
  if (payload.schema !== REQUEST_SCHEMA) {
    errors.push(`schema must be ${REQUEST_SCHEMA}`);
  }
  for (const field of ["session_id", "provider", "model"]) {
    if (typeof payload[field] !== "string" || payload[field].length === 0) {
      errors.push(`${field} must be a non-empty string`);
    }
  }
  if (!Array.isArray(payload.messages) || payload.messages.length === 0) {
    errors.push("messages must be a non-empty array");
  } else {
    payload.messages.forEach((message, index) => {
      if (!message || typeof message !== "object" || Array.isArray(message)) {
        errors.push(`messages[${index}] must be an object`);
        return;
      }
      if (typeof message.role !== "string" || message.role.length === 0) {
        errors.push(`messages[${index}].role must be a non-empty string`);
      }
      if (typeof message.content !== "string") {
        errors.push(`messages[${index}].content must be a string`);
      }
    });
  }
  if (payload.tools !== undefined && !Array.isArray(payload.tools)) {
    errors.push("tools must be an array when present");
  }
  if (
    payload.temperature !== undefined &&
    typeof payload.temperature !== "number"
  ) {
    errors.push("temperature must be a number when present");
  }
  if (
    payload.max_tool_rounds !== undefined &&
    !Number.isInteger(payload.max_tool_rounds)
  ) {
    errors.push("max_tool_rounds must be an integer when present");
  }
  if (
    payload.timeout_seconds !== undefined &&
    typeof payload.timeout_seconds !== "number"
  ) {
    errors.push("timeout_seconds must be a number when present");
  }
  return errors;
}

export function countPseudoTokens(text) {
  if (typeof text !== "string" || text.length === 0) {
    return 0;
  }
  return Math.max(1, Math.ceil(text.trim().length / 4));
}
