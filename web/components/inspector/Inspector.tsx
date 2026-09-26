"use client";

import clsx from "clsx";
import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle, Check, Circle, ListChecks, Palette, Receipt, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";

import { GlassPanel, SectionTitle, Segmented } from "@/components/glass/Glass";
import { SPECIALISTS } from "@/lib/agents";
import { money } from "@/lib/format";
import type { Brief, KitchenDesign, QCReport, Quote, Todo } from "@/lib/types";
import type { KitchenStream } from "@/lib/useKitchen";

const cardMotion = {
  initial: { opacity: 0, y: 14 },
  animate: { opacity: 1, y: 0 },
  transition: { type: "spring", stiffness: 260, damping: 26 },
} as const;

export function Inspector({ k }: { k: KitchenStream }) {
  const d = k.design;
  return (
    <div className="scroll-soft flex h-full min-h-0 flex-col gap-3 overflow-y-auto pb-1">
      <PlanCard todos={k.todos} />
      <TeamCard k={k} />
      {d?.brief && <BriefCard brief={d.brief} />}
      <QCCard qc={d?.qc} />
      <QuoteCard quote={d?.quote} design={d} />
    </div>
  );
}

function PlanCard({ todos }: { todos: Todo[] }) {
  const done = todos.filter((t) => t.status === "completed").length;
  const pct = todos.length ? done / todos.length : 0;
  return (
    <GlassPanel {...cardMotion} className="rounded-[28px] p-4">
      <SectionTitle
        icon={<ListChecks className="h-4 w-4" />}
        aside={todos.length ? <ProgressRing value={pct} label={`${done}/${todos.length}`} /> : undefined}
      >
        Plan
      </SectionTitle>
      {todos.length === 0 ? (
        <p className="text-[12.5px] text-ink-3">Kit will lay out the plan here once you start.</p>
      ) : (
        <ul className="space-y-1.5">
          {todos.map((t, i) => (
            <motion.li key={t.content} layout initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.03 }} className="flex items-center gap-2.5 text-[13px]">
              <span className="grid h-5 w-5 shrink-0 place-items-center">
                {t.status === "completed" ? (
                  <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }}
                    className="grid h-[18px] w-[18px] place-items-center rounded-full bg-accent text-accent-ink">
                    <Check className="h-3 w-3" strokeWidth={3} />
                  </motion.span>
                ) : t.status === "in_progress" ? (
                  <span className="relative grid h-[18px] w-[18px] place-items-center">
                    <span className="absolute inset-0 animate-ping rounded-full bg-accent/30" />
                    <span className="h-2.5 w-2.5 rounded-full bg-accent" />
                  </span>
                ) : (
                  <Circle className="h-[18px] w-[18px] text-ink-3/50" />
                )}
              </span>
              <span className={clsx(t.status === "completed" ? "text-ink-3 line-through decoration-ink-3/40" : "text-ink",
                t.status === "in_progress" && "font-medium")}>
                {t.content}
              </span>
            </motion.li>
          ))}
        </ul>
      )}
    </GlassPanel>
  );
}

function TeamCard({ k }: { k: KitchenStream }) {
  return (
    <GlassPanel {...cardMotion} className="rounded-[28px] p-4">
      <SectionTitle icon={<Users className="h-4 w-4" />}>Team</SectionTitle>
      <div className="grid grid-cols-5 gap-1">
        {SPECIALISTS.map((a) => {
          const runs = k.subagents.filter((s) => s.toolCall?.args?.subagent_type === a.id);
          const running = runs.some((s) => s.status === "running" || s.status === "pending");
          const done = runs.filter((s) => s.status === "complete").length;
          const Icon = a.icon;
          return (
            <div key={a.id} className="flex flex-col items-center gap-1.5" title={`${a.name}: ${a.role}`}>
              <motion.span
                animate={running ? { scale: [1, 1.08, 1] } : { scale: 1 }}
                transition={running ? { duration: 1.4, repeat: Infinity } : {}}
                className={clsx("relative grid h-11 w-11 place-items-center rounded-full text-white shadow-md transition-all",
                  !running && !done && "opacity-45 saturate-50")}
                style={{ background: `linear-gradient(160deg, ${a.hue}, color-mix(in oklab, ${a.hue} 68%, black))` }}
              >
                <Icon className="h-5 w-5" />
                {running && (
                  <span className="absolute inset-[-4px] rounded-full border-2 opacity-70"
                    style={{ borderColor: a.hue }} />
                )}
                {done > 0 && !running && (
                  <span className="absolute -right-0.5 -bottom-0.5 grid h-4 w-4 place-items-center rounded-full bg-ok text-white ring-2 ring-white/70">
                    <Check className="h-2.5 w-2.5" strokeWidth={3.5} />
                  </span>
                )}
              </motion.span>
              <span className={clsx("text-[10.5px] font-medium", running ? "text-ink" : "text-ink-3")}>{a.name}</span>
            </div>
          );
        })}
      </div>
    </GlassPanel>
  );
}

const SWATCHES: Record<string, string> = {
  sage: "#9caf88", green: "#7f9c7a", white: "#f4efe6", cream: "#efe5cf", brass: "#b5964f", gold: "#c7a55a",
  navy: "#2c3e5a", blue: "#4d6d9a", graphite: "#3d4148", charcoal: "#36454f", black: "#1f2125", oak: "#c49a6c",
  walnut: "#6b4a33", grey: "#9aa0a6", gray: "#9aa0a6", terracotta: "#c46a4a", pink: "#e3b5b0", concrete: "#a8a49c",
};

function swatch(name: string) {
  const key = Object.keys(SWATCHES).find((k) => name.toLowerCase().includes(k));
  if (key) return SWATCHES[key];
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 360;
  return `hsl(${h} 30% 60%)`;
}

function BriefCard({ brief }: { brief: Brief }) {
  return (
    <GlassPanel {...cardMotion} className="rounded-[28px] p-4">
      <SectionTitle icon={<Palette className="h-4 w-4" />}>Brief</SectionTitle>
      <div className="text-[15px] font-semibold tracking-tight">{brief.style || "Your style"}</div>
      <div className="mt-0.5 text-[12px] text-ink-3 capitalize">
        {brief.layout_type?.replaceAll("_", " ")} · {brief.cooks ?? 1} cook{(brief.cooks ?? 1) > 1 ? "s" : ""}
        {brief.budget_gbp ? ` · ${money(brief.budget_gbp)}` : ""}
      </div>
      {brief.palette && brief.palette.length > 0 && (
        <div className="mt-3 flex items-center gap-2">
          {brief.palette.map((p) => (
            <span key={p} className="flex items-center gap-1.5 text-[11px] text-ink-2">
              <span className="h-5 w-5 rounded-full shadow-inner ring-1 ring-black/10" style={{ background: swatch(p) }} />
              {p}
            </span>
          ))}
        </div>
      )}
      {(brief.door_range || brief.worktop) && (
        <div className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
          <Spec label="Doors" value={brief.door_range} />
          <Spec label="Worktop" value={brief.worktop} />
        </div>
      )}
      {brief.must_haves && brief.must_haves.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {brief.must_haves.map((m) => (
            <span key={m} className="rounded-full bg-accent-soft px-2 py-0.5 text-[11px] font-medium text-accent">{m}</span>
          ))}
        </div>
      )}
    </GlassPanel>
  );
}

function Spec({ label, value }: { label: string; value?: string | null }) {
  return (
    <div className="rounded-2xl bg-hairline px-3 py-2">
      <div className="text-[10.5px] font-medium tracking-wide text-ink-3 uppercase">{label}</div>
      <div className="font-medium">{value ?? "–"}</div>
    </div>
  );
}

function QCCard({ qc }: { qc?: QCReport | null }) {
  const color = !qc ? "var(--ink-3)" : qc.score >= 85 ? "var(--ok)" : qc.score >= 60 ? "var(--warn)" : "var(--danger)";
  return (
    <GlassPanel {...cardMotion} className="rounded-[28px] p-4">
      <SectionTitle icon={<ShieldCheck className="h-4 w-4" />}>Quality check</SectionTitle>
      {!qc ? (
        <p className="text-[12.5px] text-ink-3">The QC agent checks clearances, work triangle, landing space and more.</p>
      ) : (
        <>
          <div className="flex items-center gap-4">
            <ScoreRing score={qc.score} color={color} />
            <div className="text-[12.5px] text-ink-2">
              <div>
                <b className="text-ink">{qc.issues.filter((i) => i.severity === "blocker").length}</b> blockers ·{" "}
                <b className="text-ink">{qc.issues.filter((i) => i.severity === "warning").length}</b> warnings
              </div>
              {qc.work_triangle_mm ? <div className="text-ink-3">Work triangle {(qc.work_triangle_mm / 1000).toFixed(1)} m</div> : null}
            </div>
          </div>
          {qc.issues.length > 0 && (
            <ul className="mt-3 space-y-1.5">
              {qc.issues.map((i, n) => (
                <li key={n} className="flex gap-2 rounded-2xl bg-hairline px-3 py-2 text-[12px] leading-snug">
                  <AlertTriangle className={clsx("mt-0.5 h-3.5 w-3.5 shrink-0",
                    i.severity === "blocker" ? "text-danger" : i.severity === "warning" ? "text-warn" : "text-info")} />
                  <span>
                    {i.message}
                    {i.suggestion && <span className="block text-ink-3">{i.suggestion}</span>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </GlassPanel>
  );
}

const CATEGORY_COLORS: Record<string, string> = {
  cabinets: "#2f6f5e",
  worktops: "#a3876a",
  appliances: "#d0782f",
  labour: "#2f7fd0",
  extras: "#8a8fa0",
};

function QuoteCard({ quote, design }: { quote?: Quote | null; design?: KitchenDesign }) {
  const [view, setView] = useState<"summary" | "lines">("summary");
  const budget = design?.brief?.budget_gbp;
  const byCat = new Map<string, number>();
  for (const l of quote?.lines ?? []) byCat.set(l.category, (byCat.get(l.category) ?? 0) + l.total);
  const net = quote?.subtotal ?? 1;

  return (
    <GlassPanel {...cardMotion} className="rounded-[28px] p-4">
      <SectionTitle
        icon={<Receipt className="h-4 w-4" />}
        aside={quote ? (
          <Segmented value={view} onChange={setView} className="scale-90"
            options={[{ value: "summary", label: "Summary" }, { value: "lines", label: "Items" }]} />
        ) : undefined}
      >
        Quote
      </SectionTitle>
      {!quote ? (
        <p className="text-[12.5px] text-ink-3">An itemised quote appears once the layout passes QC.</p>
      ) : (
        <>
          <div className="flex items-end justify-between">
            <div>
              <motion.div key={quote.total} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
                className="text-[30px] leading-none font-semibold tracking-tight tabular-nums">
                {money(quote.total)}
              </motion.div>
              <div className="mt-1 text-[11.5px] text-ink-3">inc VAT · {quote.tier} tier</div>
            </div>
            {budget ? (
              <span className={clsx("rounded-full px-2.5 py-1 text-[11px] font-semibold",
                quote.total <= budget ? "bg-ok/15 text-ok" : "bg-danger/15 text-danger")}>
                {quote.total <= budget ? `${money(budget - quote.total)} under` : `${money(quote.total - budget)} over`}
              </span>
            ) : null}
          </div>
          {budget ? (
            <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-hairline">
              <motion.div className="h-full rounded-full" initial={{ width: 0 }}
                animate={{ width: `${Math.min(100, (quote.total / budget) * 100)}%` }}
                style={{ background: quote.total <= budget ? "var(--ok)" : "var(--danger)" }} />
            </div>
          ) : null}
          <AnimatePresence mode="wait" initial={false}>
            {view === "summary" ? (
              <motion.div key="s" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-4">
                <div className="flex h-2.5 overflow-hidden rounded-full">
                  {[...byCat.entries()].map(([c, v]) => (
                    <motion.div key={c} initial={{ flexGrow: 0 }} animate={{ flexGrow: v / net }}
                      style={{ background: CATEGORY_COLORS[c], flexBasis: 0 }} />
                  ))}
                </div>
                <ul className="mt-3 space-y-1.5 text-[12.5px]">
                  {[...byCat.entries()].map(([c, v]) => (
                    <li key={c} className="flex items-center justify-between">
                      <span className="flex items-center gap-2 capitalize text-ink-2">
                        <span className="h-2 w-2 rounded-full" style={{ background: CATEGORY_COLORS[c] }} />
                        {c}
                      </span>
                      <span className="font-medium tabular-nums">{money(v)}</span>
                    </li>
                  ))}
                  <li className="flex justify-between border-t border-hairline pt-1.5 text-ink-3">
                    <span>VAT (20%)</span>
                    <span className="tabular-nums">{money(quote.vat)}</span>
                  </li>
                </ul>
                <div className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
                  <Spec label="Doors" value={quote.door_range} />
                  <Spec label="Worktop" value={quote.worktop} />
                </div>
              </motion.div>
            ) : (
              <motion.ul key="l" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                className="mt-3 max-h-72 space-y-1 overflow-y-auto pr-1 text-[12px] scroll-soft">
                {quote.lines.map((l, i) => (
                  <li key={i} className="flex justify-between gap-3 border-b border-hairline py-1 last:border-0">
                    <span className="text-ink-2">
                      {l.qty !== 1 && <span className="text-ink-3 tabular-nums">{l.qty}× </span>}
                      {l.description}
                    </span>
                    <span className="shrink-0 font-medium tabular-nums">{money(l.total)}</span>
                  </li>
                ))}
              </motion.ul>
            )}
          </AnimatePresence>
        </>
      )}
    </GlassPanel>
  );
}

function ProgressRing({ value, label }: { value: number; label: string }) {
  const r = 9;
  const c = 2 * Math.PI * r;
  return (
    <span className="flex items-center gap-1.5 text-[11px] font-medium text-ink-3 tabular-nums">
      {label}
      <svg width="24" height="24" viewBox="0 0 24 24" className="-rotate-90">
        <circle cx="12" cy="12" r={r} fill="none" stroke="var(--hairline)" strokeWidth="3" />
        <motion.circle cx="12" cy="12" r={r} fill="none" stroke="var(--accent)" strokeWidth="3" strokeLinecap="round"
          strokeDasharray={c} animate={{ strokeDashoffset: c * (1 - value) }} />
      </svg>
    </span>
  );
}

function ScoreRing({ score, color }: { score: number; color: string }) {
  const r = 26;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-16 w-16 shrink-0">
      <svg viewBox="0 0 64 64" className="h-16 w-16 -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--hairline)" strokeWidth="6" />
        <motion.circle cx="32" cy="32" r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - score / 100) }}
          transition={{ duration: 1, ease: "easeOut" }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-[17px] font-semibold tabular-nums" style={{ color }}>
        {score}
      </div>
    </div>
  );
}
