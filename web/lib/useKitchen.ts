"use client";

import {
  useStream,
  type DefaultSubagentStates,
  type DefaultToolCall,
  type UseDeepAgentStream,
  type UseDeepAgentStreamOptions,
} from "@langchain/langgraph-sdk/react";
import { useCallback, useMemo } from "react";

import type { ApprovalRequest, KitchenDesign, KitchenState } from "./types";

const API_URL =
  process.env.NEXT_PUBLIC_LANGGRAPH_API_URL ??
  (typeof window !== "undefined" ? `${window.location.origin}/api/langgraph` : "http://localhost:3000/api/langgraph");

type Bag = { InterruptType: ApprovalRequest };
type Stream = UseDeepAgentStream<KitchenState, DefaultToolCall, DefaultSubagentStates, Bag>;

export function useKitchen(threadId: string | null, onThreadId: (id: string) => void) {
  const options: UseDeepAgentStreamOptions<KitchenState, Bag> = {
    apiUrl: API_URL,
    assistantId: "kitchen_designer",
    threadId,
    onThreadId,
    reconnectOnMount: true,
    fetchStateHistory: false,
    filterSubagentMessages: true,
  };
  // The SDK only infers deep-agent stream types from a JS agent; our agent is Python, so opt in explicitly.
  const stream = useStream(options as never) as unknown as Stream;

  const subagents = useMemo(() => [...stream.subagents.values()], [stream.subagents]);

  /** The freshest design: a running sub-agent's working copy is newer than the parent's until it merges back. */
  const design: KitchenDesign | undefined = useMemo(() => {
    let best = stream.values?.design;
    for (const sa of subagents) {
      const d = (sa.values as KitchenState | undefined)?.design;
      if (sa.status === "running" && d && (d.version ?? 0) > (best?.version ?? -1)) best = d;
    }
    return best;
  }, [stream.values, subagents]);

  const send = useCallback(
    (text: string) =>
      stream.submit(
        { messages: [{ type: "human", content: text }] },
        {
          streamSubgraphs: true,
          optimisticValues: (prev) => ({
            ...prev,
            messages: [...(prev.messages ?? []), { type: "human", content: text, id: `optimistic-${Date.now()}` }],
          }),
        },
      ),
    [stream],
  );

  const resume = useCallback(
    (choice: string, comment?: string) =>
      stream.submit(null, { command: { resume: { choice, comment } }, streamSubgraphs: true }),
    [stream],
  );

  return {
    messages: stream.messages,
    todos: stream.values?.todos ?? [],
    design,
    subagents,
    getSubagent: stream.getSubagent,
    interrupt: stream.interrupt?.value as ApprovalRequest | undefined,
    isLoading: stream.isLoading,
    isThreadLoading: stream.isThreadLoading,
    error: stream.error,
    send,
    resume,
    stop: stream.stop,
  };
}

export type KitchenStream = ReturnType<typeof useKitchen>;
