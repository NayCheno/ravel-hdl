#!/usr/bin/env node
import { performance } from "node:perf_hooks";
import {
  RESPONSE_SCHEMA,
  countPseudoTokens,
  validateRequest,
} from "./schemas.js";
import { lastUserText, mockToolCalls } from "./ravel_tools.js";

function writeJson(payload) {
  process.stdout.write(`${JSON.stringify(payload)}\n`);
}

function responseBase(request, startedAt) {
  const messages = Array.isArray(request?.messages) ? request.messages : [];
  const inputText = messages
    .map((message) => (typeof message?.content === "string" ? message.content : ""))
    .join("\n");
  const content = `mock pi response: ${lastUserText(messages)}`;
  const inputTokens = countPseudoTokens(inputText);
  const outputTokens = countPseudoTokens(content);
  return {
    schema: RESPONSE_SCHEMA,
    session_id:
      typeof request?.session_id === "string" ? request.session_id : "invalid-session",
    status: "ok",
    provider: typeof request?.provider === "string" ? request.provider : "mock",
    model: typeof request?.model === "string" ? request.model : "mock-model",
    stop_reason: "stop",
    content,
    tool_calls: mockToolCalls(request?.tools),
    usage: {
      input_tokens: inputTokens,
      output_tokens: outputTokens,
      total_tokens: inputTokens + outputTokens,
      cost_total_usd: 0,
      accounting: "mock_pseudo_tokens",
    },
    latency_ms: Math.max(0, Math.round(performance.now() - startedAt)),
    bridge: {
      name: "ravel-pi-bridge",
      mode: "mock",
      protocol: "jsonl-stdin-stdout",
    },
    claim_boundary:
      "Phase A mock sidecar contract only; no live LLM quality or Pi tool-feedback effect is claimed.",
  };
}

async function main() {
  if (process.argv.includes("--version")) {
    process.stdout.write("ravel-pi-bridge 0.1.0\n");
    return;
  }

  let input = "";
  process.stdin.setEncoding("utf8");
  for await (const chunk of process.stdin) {
    input += chunk;
  }

  let hadError = false;
  for (const [lineIndex, line] of input.split(/\r?\n/).entries()) {
    if (!line.trim()) {
      continue;
    }
    const startedAt = performance.now();
    let request;
    try {
      request = JSON.parse(line);
    } catch (error) {
      hadError = true;
      writeJson({
        schema: RESPONSE_SCHEMA,
        session_id: "invalid-json",
        status: "request_invalid",
        provider: "mock",
        model: "mock-model",
        stop_reason: "error",
        content: "",
        tool_calls: [],
        usage: {
          input_tokens: 0,
          output_tokens: 0,
          total_tokens: 0,
          cost_total_usd: 0,
          accounting: "mock_pseudo_tokens",
        },
        latency_ms: Math.max(0, Math.round(performance.now() - startedAt)),
        error: `line ${lineIndex + 1}: ${error.message}`,
        claim_boundary:
          "Invalid request evidence only; no live LLM quality or Pi tool-feedback effect is claimed.",
      });
      continue;
    }

    const validationErrors = validateRequest(request);
    if (validationErrors.length > 0) {
      hadError = true;
      const response = responseBase(request, startedAt);
      response.status = "request_invalid";
      response.stop_reason = "error";
      response.content = "";
      response.error = validationErrors.join("; ");
      response.usage.output_tokens = 0;
      response.usage.total_tokens = response.usage.input_tokens;
      writeJson(response);
      continue;
    }

    writeJson(responseBase(request, startedAt));
  }

  if (hadError) {
    process.exitCode = 1;
  }
}

main().catch((error) => {
  writeJson({
    schema: RESPONSE_SCHEMA,
    session_id: "bridge-crash",
    status: "runner_failed",
    provider: "mock",
    model: "mock-model",
    stop_reason: "error",
    content: "",
    tool_calls: [],
    usage: {
      input_tokens: 0,
      output_tokens: 0,
      total_tokens: 0,
      cost_total_usd: 0,
      accounting: "mock_pseudo_tokens",
    },
    latency_ms: 0,
    error: error instanceof Error ? error.message : String(error),
    claim_boundary:
      "Bridge failure evidence only; no live LLM quality or Pi tool-feedback effect is claimed.",
  });
  process.exitCode = 1;
});
