"use client";

import { motion } from "motion/react";
import { Sparkles } from "lucide-react";
import { useState } from "react";

import { GlassButton } from "@/components/glass/Glass";
import type { ApprovalRequest } from "@/lib/types";

export function ApprovalCard({
  request,
  onRespond,
  disabled,
}: {
  request: ApprovalRequest;
  onRespond: (choice: string, comment?: string) => void;
  disabled?: boolean;
}) {
  const [comment, setComment] = useState("");
  return (
    <motion.div
      initial={{ opacity: 0, y: 16, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 260, damping: 24 }}
      className="glass glass-strong glass-lens rounded-[24px] p-4"
    >
      <div className="flex items-center gap-2 text-[11px] font-semibold tracking-wide text-accent uppercase">
        <Sparkles className="h-3.5 w-3.5" /> Your review
      </div>
      <h3 className="mt-1.5 text-[15px] font-semibold tracking-tight">{request.title}</h3>
      <p className="mt-1 text-[13px] leading-relaxed text-ink-2">{request.summary}</p>
      <input
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        placeholder="Add a note (optional)"
        className="mt-3 h-9 w-full rounded-full bg-hairline px-3.5 text-[13px] outline-none placeholder:text-ink-3 focus:ring-2 focus:ring-accent/40"
      />
      <div className="mt-3 flex flex-wrap gap-2">
        {request.options.map((opt, i) => (
          <GlassButton
            key={opt}
            size="sm"
            variant={i === 0 ? "tint" : "glass"}
            disabled={disabled}
            onClick={() => onRespond(opt, comment || undefined)}
          >
            {opt}
          </GlassButton>
        ))}
      </div>
    </motion.div>
  );
}
