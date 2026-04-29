import {
  CopilotRuntime,
  GoogleGenerativeAIAdapter,
  copilotRuntimeNextJSAppRouterEndpoint,
} from "@copilotkit/runtime";

// One runtime instance shared across requests (stateless — safe)
const runtime = new CopilotRuntime();

// Uses GOOGLE_GENERATIVE_AI_API_KEY env var automatically
const serviceAdapter = new GoogleGenerativeAIAdapter({ model: "gemini-1.5-flash" });

export const POST = async (req: Request) => {
  const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
    runtime,
    serviceAdapter,
    endpoint: "/api/copilotkit",
  });
  return handleRequest(req);
};
