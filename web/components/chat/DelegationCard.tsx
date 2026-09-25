"use client";

import clsx from "clsx";
import { AnimatePresence, motion } from "motion/react";
import { Check, ChevronDown, Loader2, X } from "lucide-react";
import { useState } from "react";

import { agentMeta } from "@/lib/agents";

import { Markdown } from "./Markdown";

export interface Delegation {
  id: string;
  agent: string;
  description: string;
  status: "pending" | "running" | "complete" | "error";
  result?: string | null;
  steps?: string[];
}

/** A sub-agent hand-off shown inline in the chat: who's working, on what, and what they reported back. */
export function DelegationCard({ d }: { d: Delegation }) {
  const [open, setOpen] = useState(false);
  const meta = agentMeta(d.agent);
  const Icon = meta.icon;
  const running = d.status === "running" || d.status === "pending";

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 8, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      className="glass overflow-hidden rounded-[20px]"
    >
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center gap-3 px-3 py-2.5 text-left">
        <span
          className="relative grid h-8 w-8 shrink-0 place-items-center rounded-full text-white shadow-sm"
          style={{ background: `linear-gradient(160deg, ${meta.hue}, color-mix(in oklab, ${meta.hue} 70%, black))` }}
        >
          <Icon className="h-4 w-4" />
          {running && (
            <motion.span
              className="absolute inset-[-3px] rounded-full border-2"
              style={{ borderColor: meta.hue, borderTopColor: "transparent" }}
              animate={{ rotate: 360 }}
              transition={{ duration: 1.1, repeat: Infinity, ease: "linear" }}
            />
          )}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-1.5 text-[13px] font-semibold">
            {meta.name}
            <span className="font-normal text-ink-3">· {meta.role}</span>
          </span>
          <span className={clsx("block truncate text-[12px]", running ? "shimmer-text" : "text-ink-3")}>
            {running ? d.steps?.at(-1) ?? d.description : d.result?.split("\n")[0] ?? d.description}
          </span>
        </span>
        <span className="shrink-0">
          {running ? (
            <Loader2 className="h-4 w-4 animate-spin text-ink-3" />
          ) : d.status === "error" ? (
            <X className="h-4 w-4 text-danger" />
          ) : (
            <span className="grid h-5 w-5 place-items-center rounded-full bg-ok/15 text-ok">
              <Check className="h-3 w-3" strokeWidth={3} />
            </span>
          )}
        </span>
        <ChevronDown className={clsx("h-4 w-4 shrink-0 text-ink-3 transition-transform", open && "rotate-180")} />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t border-hairline"
          >
            <div className="space-y-2 px-4 py-3 text-[12.5px] leading-relaxed text-ink-2">
              <div>
                <div className="text-[11px] font-semibold tracking-wide text-ink-3 uppercase">Task</div>
                {d.description}
              </div>
              {d.steps && d.steps.length > 0 && (
                <div>
                  <div className="text-[11px] font-semibold tracking-wide text-ink-3 uppercase">Tools used</div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {d.steps.map((s, i) => (
                      <span key={i} className="rounded-full bg-hairline px-2 py-0.5 text-[11px]">{s}</span>
                    ))}
                  </div>
                </div>
              )}
              {d.result && (
                <div>
                  <div className="text-[11px] font-semibold tracking-wide text-ink-3 uppercase">Report</div>
                  <Markdown text={d.result} />
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
