export function mockToolCalls(toolNames) {
  if (!Array.isArray(toolNames)) {
    return [];
  }
  return toolNames
    .filter((name) => typeof name === "string" && name.length > 0)
    .map((name) => ({
      name,
      ok: true,
      mode: "mock",
      diagnostic_codes: [],
      claim_boundary:
        "Mock tool result only; this is not compiler, verification, or synthesis evidence.",
    }));
}

export function lastUserText(messages) {
  if (!Array.isArray(messages)) {
    return "";
  }
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    const message = messages[index];
    if (message && message.role === "user" && typeof message.content === "string") {
      return message.content;
    }
  }
  return "";
}
