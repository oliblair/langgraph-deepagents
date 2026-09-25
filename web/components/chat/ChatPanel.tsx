"use client";

import clsx from "clsx";
import { AnimatePresence, motion } from "motion/react";
import { Home, Sparkles } from "lucide-react";
import { useEffect, useMemo, useRef } from "react";

import { GlassPanel } from "@/components/glass/Glass";
import { textOf } from "@/lib/format";
import type { KitchenStream } from "@/lib/useKitchen";

import { ApprovalCard } from "./ApprovalCard";
import { Composer } from "./Composer";
import { DelegationCard, type Delegation } from "./DelegationCard";
import { Markdown } from "./Markdown";

const SUGGESTIONS = [
  "4.2 × 3.8 m room, window on the north wall, door bottom right. Family of four, £28k, modern Shaker with an island.",
  "Small galley, 2.4 × 3.6 m, £12k budget, contemporary handleless, lots of storage.",
  "Square 4 × 4 m kitchen for a keen cook: range cooker, U-shape, about £35k.",
];

export const STEP_LABELS: Record<string, string> = {
  get_design: "Reviewing the design",
  set_room: "Setting up the room",
  update_brief: "Writing the brief",
  list_finishes: "Browsing finishes",
  search_appliances: "Searching the catalogue",
  get_appliance: "Checking specs",
  select_appliances: "Saving the appliance schedule",
  place_run: "Placing a wall run",
  place_island: "Placing the island",
  remove_items: "Removing units",
  run_qc: "Running quality checks",
  price_quote: "Pricing the quote",
  compare_tiers: "Comparing tiers",
  read_file: "Reading guidelines",
  ls: "Browsing guidelines",
  glob: "Browsing guidelines",
};

type ToolCall = { id?: string; name: string; args: Record<string, unknown> };
type Msg = { id?: string; type: string; content: unknown; tool_calls?: ToolCall[]; tool_call_id?: string; name?: string };

type Row =
  | { kind: "human"; id: string; text: string }
  | { kind: "ai"; id: string; text: string }
  | { kind: "delegation"; id: string; d: Delegation }
  | { kind: "event"; id: string; text: string };

export function ChatPanel({ k }: { k: KitchenStream }) {
  const scroller = useRef<HTMLDivElement>(null);
  const messages = k.messages as unknown as Msg[];

  const rows = useMemo<Row[]>(() => {
    const toolResults = new Map<string, string>();
    for (const m of messages) if (m.type === "tool" && m.tool_call_id) toolResults.set(m.tool_call_id, textOf(m.content));

    const out: Row[] = [];
    messages.forEach((m, i) => {
      const id = m.id ?? `m${i}`;
      if (m.type === "human") out.push({ kind: "human", id, text: textOf(m.content) });
      if (m.type !== "ai") return;
      const text = textOf(m.content).trim();
      if (text) out.push({ kind: "ai", id, text });
      for (const tc of m.tool_calls ?? []) {
        const tcId = tc.id ?? `${id}-${tc.name}`;
        if (tc.name === "task") {
          const sa = tc.id ? k.getSubagent(tc.id) : undefined;
          const saMsgs = (sa?.messages ?? []) as unknown as Msg[];
          const steps = saMsgs.flatMap((sm) => (sm.tool_calls ?? []).map((c) => STEP_LABELS[c.name] ?? c.name));
          const result = sa?.result ?? toolResults.get(tcId) ?? null;
          out.push({
            kind: "delegation",
            id: tcId,
            d: {
              id: tcId,
              agent: String(tc.args?.subagent_type ?? ""),
              description: String(tc.args?.description ?? ""),
              status: sa?.status ?? (result != null ? "complete" : "running"),
              result,
              steps,
            },
          });
        } else if (tc.name === "set_room" && toolResults.has(tcId)) {
          const r = tc.args as { width?: number; depth?: number };
          out.push({ kind: "event", id: tcId, text: `Room set up · ${(r.width ?? 0) / 1000} × ${(r.depth ?? 0) / 1000} m` });
        } else if (tc.name === "present_for_approval" && toolResults.has(tcId)) {
          out.push({ kind: "event", id: tcId, text: toolResults.get(tcId)!.split("\n")[0] });
        }
      }
    });
    return out;
  }, [messages, k]);

  const last = messages.at(-1);
  const thinking = k.isLoading && (!last || last.type === "human" || last.type === "tool");

  const lastRow = rows.at(-1);
  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [rows.length, lastRow, k.interrupt, thinking]);

  return (
    <GlassPanel className="flex h-full min-h-0 flex-col overflow-hidden rounded-[32px]">
      <div ref={scroller} className="scroll-soft flex-1 space-y-3 overflow-y-auto px-4 pt-5 pb-3">
        {rows.length === 0 && !k.isThreadLoading && <Welcome onPick={k.send} />}
        <AnimatePresence initial={false}>
          {rows.map((row) => (
            <motion.div
              key={row.id}
              layout="position"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ type: "spring", stiffness: 380, damping: 32 }}
            >
              {row.kind === "human" && (
                <div className="flex justify-end">
                  <div className="glass-tint max-w-[85%] rounded-[22px] rounded-br-md px-4 py-2.5 text-[14px] leading-relaxed">
                    {row.text}
                  </div>
                </div>
              )}
              {row.kind === "ai" && (
                <div className="flex gap-2.5">
                  <KitAvatar />
                  <div className="min-w-0 flex-1 pt-0.5 text-[14px] leading-relaxed text-ink">
                    <Markdown text={row.text} />
                  </div>
                </div>
              )}
              {row.kind === "delegation" && (
                <div className="pl-[42px]">
                  <DelegationCard d={row.d} />
                </div>
              )}
              {row.kind === "event" && (
                <div className="flex justify-center">
                  <span className="rounded-full bg-hairline px-3 py-1 text-[11px] font-medium text-ink-3">{row.text}</span>
                </div>
              )}
            </motion.div>
          ))}
        </AnimatePresence>
        {thinking && (
          <div className="flex items-center gap-2.5">
            <KitAvatar pulse />
            <span className="shimmer-text text-[13px]">Kit is thinking…</span>
          </div>
        )}
        {k.interrupt?.type === "approval" && (
          <div className="pl-[42px]">
            <ApprovalCard request={k.interrupt} onRespond={k.resume} disabled={k.isLoading} />
          </div>
        )}
        {k.error ? (
          <div className="rounded-2xl bg-danger/10 px-3 py-2 text-[12px] text-danger">
            Couldn&apos;t reach the agent server. Is <code>langgraph dev</code> running?
          </div>
        ) : null}
      </div>
      <div className="px-3 pb-3">
        <Composer
          onSend={k.send}
          onStop={k.stop}
          busy={k.isLoading}
          disabled={!!k.interrupt}
          placeholder={k.interrupt ? "Choose an option above…" : rows.length ? "Ask for a change…" : "Describe your kitchen…"}
        />
      </div>
    </GlassPanel>
  );
}

function KitAvatar({ pulse }: { pulse?: boolean }) {
  return (
    <span
      className={clsx(
        "grid h-8 w-8 shrink-0 place-items-center rounded-full text-white shadow-md",
        pulse && "animate-pulse",
      )}
      style={{ background: "linear-gradient(160deg, var(--accent-2), var(--accent))" }}
    >
      <Sparkles className="h-4 w-4" />
    </span>
  );
}

function Welcome({ onPick }: { onPick: (t: string) => void }) {
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="px-1 pt-6 pb-2">
      <div
        className="grid h-12 w-12 place-items-center rounded-2xl text-white shadow-lg"
        style={{ background: "linear-gradient(160deg, var(--accent-2), var(--accent))" }}
      >
        <Home className="h-6 w-6" />
      </div>
      <h2 className="mt-4 text-[22px] font-semibold tracking-tight">Hi, I&apos;m Kit.</h2>
      <p className="mt-1 text-[14px] leading-relaxed text-ink-2">
        I lead a small team of specialists — planner, appliance expert, layout designer, QC and pricing. Tell me
        about your room and we&apos;ll design your kitchen together.
      </p>
      <div className="mt-5 space-y-2">
        {SUGGESTIONS.map((s) => (
          <motion.button
            key={s}
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.99 }}
            onClick={() => onPick(s)}
            className="glass block w-full rounded-[18px] px-3.5 py-2.5 text-left text-[13px] leading-snug text-ink-2"
          >
            {s}
          </motion.button>
        ))}
      </div>
    </motion.div>
  );
}
