"use client";

import { Box, Moon, PanelsTopLeft, Plus, Ruler, Sun, SunMoon } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useState, useSyncExternalStore } from "react";

import { FloorPlan } from "@/components/canvas/FloorPlan";
import { ChatPanel, STEP_LABELS } from "@/components/chat/ChatPanel";
import { Backdrop } from "@/components/glass/Backdrop";
import { GlassButton, GlassPanel, Segmented } from "@/components/glass/Glass";
import { Inspector } from "@/components/inspector/Inspector";
import { agentMeta } from "@/lib/agents";
import { useKitchen } from "@/lib/useKitchen";

type View = "plan" | "elevation" | "3d";
type Theme = "system" | "light" | "dark";

export function Studio() {
  const router = useRouter();
  const params = useSearchParams();
  const threadId = params.get("thread");
  const setThreadId = useCallback((id: string) => router.replace(`/?thread=${id}`, { scroll: false }), [router]);
  const k = useKitchen(threadId, setThreadId);
  const [view, setView] = useState<View>("plan");

  const busyLabel = useMemo(() => {
    const active = k.subagents.find((s) => s.status === "running");
    if (!active) return null;
    const meta = agentMeta(active.toolCall?.args?.subagent_type as string);
    const msgs = active.messages as unknown as { tool_calls?: { name: string }[] }[];
    const lastTool = msgs.flatMap((m) => m.tool_calls ?? []).at(-1)?.name;
    return `${meta.name} · ${lastTool ? STEP_LABELS[lastTool] ?? lastTool : "Thinking"}…`;
  }, [k.subagents]);

  return (
    <div className="flex h-dvh flex-col gap-3 p-3 lg:overflow-hidden">
      <Backdrop />
      <Toolbar
        view={view}
        onView={setView}
        onNew={() => router.replace("/", { scroll: false })}
        title={k.design?.brief?.style ? `${k.design.brief.style} kitchen` : "New kitchen"}
      />
      <main className="grid min-h-0 flex-1 grid-cols-1 gap-3 lg:grid-cols-[minmax(340px,400px)_1fr_minmax(300px,340px)]">
        <section className="order-2 h-[70dvh] min-h-0 lg:order-1 lg:h-auto">
          <ChatPanel k={k} />
        </section>
        <section className="order-1 h-[60dvh] min-h-0 lg:order-2 lg:h-auto">
          <FloorPlan design={k.design} busyLabel={busyLabel} />
        </section>
        <aside className="order-3 min-h-0">
          <Inspector k={k} />
        </aside>
      </main>
    </div>
  );
}

function Toolbar({ view, onView, onNew, title }: { view: View; onView: (v: View) => void; onNew: () => void; title: string }) {
  return (
    <GlassPanel lens className="flex h-14 shrink-0 items-center justify-between gap-3 rounded-full px-2.5 pl-3">
      <div className="flex min-w-0 items-center gap-2.5">
        <span
          className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-white shadow-md"
          style={{ background: "linear-gradient(160deg, var(--accent-2), var(--accent))" }}
        >
          <PanelsTopLeft className="h-[18px] w-[18px]" />
        </span>
        <div className="min-w-0 leading-tight">
          <div className="text-[14px] font-semibold tracking-tight">Chat Driven Kitchen Designer</div>
          <div className="truncate text-[11.5px] text-ink-3">{title}</div>
        </div>
      </div>
      <Segmented
        className="hidden md:flex"
        value={view}
        onChange={onView}
        options={[
          { value: "plan", label: <span className="flex items-center gap-1.5"><Ruler className="h-3.5 w-3.5" />Plan</span> },
          { value: "elevation", label: "Elevation", disabled: true },
          { value: "3d", label: <span className="flex items-center gap-1.5"><Box className="h-3.5 w-3.5" />3D</span>, disabled: true },
        ]}
      />
      <div className="flex items-center gap-1.5">
        <ThemeToggle />
        <GlassButton variant="tint" size="md" onClick={onNew}>
          <Plus className="h-4 w-4" /> <span className="hidden sm:inline">New design</span>
        </GlassButton>
      </div>
    </GlassPanel>
  );
}

const THEME_EVENT = "kit-theme-change";

function readTheme(): Theme {
  try {
    const t = localStorage.getItem("kit-theme");
    return t === "light" || t === "dark" ? t : "system";
  } catch {
    return "system";
  }
}

function writeTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
  try {
    localStorage.setItem("kit-theme", theme);
  } catch {}
  window.dispatchEvent(new Event(THEME_EVENT));
}

function subscribeTheme(cb: () => void) {
  window.addEventListener(THEME_EVENT, cb);
  return () => window.removeEventListener(THEME_EVENT, cb);
}

function ThemeToggle() {
  const theme = useSyncExternalStore(subscribeTheme, readTheme, () => "system" as Theme);
  const setTheme = writeTheme;
  const next: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
  const Icon = theme === "light" ? Sun : theme === "dark" ? Moon : SunMoon;
  return (
    <GlassButton size="icon" onClick={() => setTheme(next[theme])} aria-label={`Theme: ${theme}`} title={`Theme: ${theme}`}>
      <Icon className="h-4 w-4" />
    </GlassButton>
  );
}
