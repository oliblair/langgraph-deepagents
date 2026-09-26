"use client";

import clsx from "clsx";
import { AnimatePresence, motion } from "motion/react";
import { Layers, Maximize2, Minus, Plus, Triangle } from "lucide-react";
import { useCallback, useMemo, useRef, useState, type PointerEvent, type WheelEvent } from "react";

import { GlassButton, GlassPanel } from "@/components/glass/Glass";
import { CATEGORY_LABEL, categoryOf, hasCategory } from "@/lib/appliances";
import { metres } from "@/lib/format";
import type { KitchenDesign, Opening, PlacedItem, Room, Severity, Wall } from "@/lib/types";

const WALL_T = 140; // drawn wall thickness (mm)
const MARGIN = 700; // space around the room for dimensions (mm)
const spring = { type: "spring", stiffness: 170, damping: 24 } as const;

type Hover = { item: PlacedItem; x: number; y: number } | null;

export function FloorPlan({ design, busyLabel }: { design?: KitchenDesign; busyLabel?: string | null }) {
  const room = design?.room;
  const items = useMemo(() => design?.items ?? [], [design?.items]);
  const [showWall, setShowWall] = useState(true);
  const [showTriangle, setShowTriangle] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hover, setHover] = useState<Hover>(null);
  const drag = useRef<{ x: number; y: number; px: number; py: number } | null>(null);
  const wrap = useRef<HTMLDivElement>(null);

  const severityById = useMemo(() => {
    const m = new Map<string, Severity>();
    const rank = { blocker: 3, warning: 2, info: 1 } as const;
    for (const issue of design?.qc?.issues ?? []) {
      for (const id of issue.item_ids) {
        const cur = m.get(id);
        if (!cur || rank[issue.severity] > rank[cur]) m.set(id, issue.severity);
      }
    }
    return m;
  }, [design?.qc]);

  const onWheel = useCallback((e: WheelEvent) => {
    setZoom((z) => Math.min(4, Math.max(0.5, z * (e.deltaY > 0 ? 0.92 : 1.08))));
  }, []);
  const onPointerDown = (e: PointerEvent) => {
    drag.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y };
    (e.target as Element).setPointerCapture?.(e.pointerId);
  };
  const onPointerMove = (e: PointerEvent) => {
    if (!drag.current) return;
    setPan({ x: drag.current.px + (e.clientX - drag.current.x), y: drag.current.py + (e.clientY - drag.current.y) });
  };
  const onPointerUp = () => (drag.current = null);
  const reset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  const base = items.filter((i) => i.layer !== "wall");
  const wallUnits = items.filter((i) => i.layer === "wall");

  return (
    <GlassPanel className="flex h-full min-h-[420px] flex-col overflow-hidden rounded-[32px]">
      {/* Header */}
      <div className="flex items-center justify-between gap-3 px-5 pt-4 pb-2">
        <div>
          <h1 className="text-[15px] font-semibold tracking-tight">Floor plan</h1>
          <p className="text-[12px] text-ink-3">
            {room ? `${metres(room.width)} × ${metres(room.depth)} · ${items.length} items` : "Waiting for room details"}
            {design?.version ? ` · v${design.version}` : ""}
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <GlassButton size="sm" variant={showWall ? "glass" : "ghost"} onClick={() => setShowWall((v) => !v)}
            aria-pressed={showWall} title="Show wall units">
            <Layers className="h-3.5 w-3.5" /> <span className="hidden sm:inline">Wall units</span>
          </GlassButton>
          <GlassButton size="sm" variant={showTriangle ? "glass" : "ghost"} onClick={() => setShowTriangle((v) => !v)}
            aria-pressed={showTriangle} title="Show work triangle">
            <Triangle className="h-3.5 w-3.5" /> <span className="hidden sm:inline">Triangle</span>
          </GlassButton>
        </div>
      </div>

      {/* Canvas */}
      <div
        ref={wrap}
        className="relative mx-3 mb-3 flex-1 cursor-grab touch-none overflow-hidden rounded-[24px] active:cursor-grabbing"
        style={{ background: "var(--plan-paper)" }}
        onWheel={onWheel}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => {
          onPointerUp();
          setHover(null);
        }}
      >
        <GridBackground />
        {room ? (
          <motion.div
            className="absolute inset-0 flex items-center justify-center p-6"
            animate={{ scale: zoom, x: pan.x, y: pan.y }}
            transition={{ type: "spring", stiffness: 300, damping: 35 }}
          >
            <svg
              viewBox={`${-MARGIN} ${-MARGIN} ${room.width + 2 * MARGIN} ${room.depth + 2 * MARGIN}`}
              className="h-full w-full overflow-visible"
              role="img"
              aria-label="Kitchen floor plan"
            >
              <RoomShell room={room} />
              <Dimensions room={room} />
              <AnimatePresence>
                {base.map((it) => (
                  <ItemShape key={it.id} item={it} severity={severityById.get(it.id)}
                    onHover={(h) => setHover(h ? { item: it, ...h } : null)} wrap={wrap} />
                ))}
              </AnimatePresence>
              <AnimatePresence>
                {showWall &&
                  wallUnits.map((it) => (
                    <ItemShape key={it.id} item={it} severity={severityById.get(it.id)}
                      onHover={(h) => setHover(h ? { item: it, ...h } : null)} wrap={wrap} />
                  ))}
              </AnimatePresence>
              {showTriangle && design?.qc?.work_triangle && (
                <WorkTriangle points={design.qc.work_triangle} total={design.qc.work_triangle_mm ?? 0} />
              )}
              <Compass room={room} />
            </svg>
          </motion.div>
        ) : (
          <EmptyPlan />
        )}

        {/* Busy indicator */}
        <AnimatePresence>
          {busyLabel && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="pointer-events-none absolute top-3 left-1/2 -translate-x-1/2"
            >
              <div className="glass glass-lens flex items-center gap-2 rounded-full px-3.5 py-1.5 text-[12px] font-medium">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent opacity-60" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-accent" />
                </span>
                <span className="shimmer-text">{busyLabel}</span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Tooltip */}
        {hover && <ItemTooltip hover={hover} />}

        {/* Zoom controls + legend */}
        <div className="absolute right-3 bottom-3 flex flex-col gap-1.5">
          <GlassButton size="icon" className="h-9 w-9" onClick={() => setZoom((z) => Math.min(4, z * 1.2))} aria-label="Zoom in">
            <Plus className="h-4 w-4" />
          </GlassButton>
          <GlassButton size="icon" className="h-9 w-9" onClick={() => setZoom((z) => Math.max(0.5, z / 1.2))} aria-label="Zoom out">
            <Minus className="h-4 w-4" />
          </GlassButton>
          <GlassButton size="icon" className="h-9 w-9" onClick={reset} aria-label="Fit to view">
            <Maximize2 className="h-4 w-4" />
          </GlassButton>
        </div>
        {room && <Legend />}
      </div>
    </GlassPanel>
  );
}

/* -------------------------------------------------------------------------- */

function GridBackground() {
  return (
    <div
      aria-hidden
      className="absolute inset-0"
      style={{
        backgroundImage:
          "linear-gradient(var(--plan-grid) 1px, transparent 1px), linear-gradient(90deg, var(--plan-grid) 1px, transparent 1px)",
        backgroundSize: "24px 24px",
        maskImage: "radial-gradient(ellipse at center, black 40%, transparent 85%)",
      }}
    />
  );
}

function openingRect(room: Room, op: Opening): { x: number; y: number; w: number; h: number } {
  const t = WALL_T;
  switch (op.wall) {
    case "N":
      return { x: op.offset, y: -t, w: op.width, h: t };
    case "S":
      return { x: op.offset, y: room.depth, w: op.width, h: t };
    case "W":
      return { x: -t, y: op.offset, w: t, h: op.width };
    case "E":
      return { x: room.width, y: op.offset, w: t, h: op.width };
  }
}

function servicePoint(room: Room, wall: Wall, offset: number) {
  return { N: [offset, 60], S: [offset, room.depth - 60], W: [60, offset], E: [room.width - 60, offset] }[wall];
}

function RoomShell({ room }: { room: Room }) {
  const t = WALL_T;
  return (
    <g>
      <rect x={0} y={0} width={room.width} height={room.depth} fill="var(--plan-paper)" />
      {/* Walls as a thick frame */}
      <path
        d={`M${-t},${-t} H${room.width + t} V${room.depth + t} H${-t} Z M0,0 V${room.depth} H${room.width} V0 Z`}
        fill="var(--plan-wall)"
        fillRule="evenodd"
      />
      {room.openings.map((op) => {
        const r = openingRect(room, op);
        if (op.type === "window") {
          const horiz = op.wall === "N" || op.wall === "S";
          return (
            <g key={op.id}>
              <rect {...{ x: r.x, y: r.y, width: r.w, height: r.h }} fill="var(--plan-paper)" />
              <rect {...{ x: r.x, y: r.y, width: r.w, height: r.h }} fill="var(--plan-window)" opacity={0.35} />
              {horiz ? (
                <line x1={r.x} x2={r.x + r.w} y1={r.y + r.h / 2} y2={r.y + r.h / 2} stroke="var(--plan-window)" strokeWidth={18} />
              ) : (
                <line y1={r.y} y2={r.y + r.h} x1={r.x + r.w / 2} x2={r.x + r.w / 2} stroke="var(--plan-window)" strokeWidth={18} />
              )}
            </g>
          );
        }
        // Door: gap in the wall + leaf and swing arc into the room.
        const w = op.width;
        let hinge: [number, number], leafEnd: [number, number], arcEnd: [number, number], sweep: number;
        switch (op.wall) {
          case "S":
            hinge = [op.offset + w, room.depth];
            leafEnd = [op.offset + w, room.depth - w];
            arcEnd = [op.offset, room.depth];
            sweep = 0;
            break;
          case "N":
            hinge = [op.offset, 0];
            leafEnd = [op.offset, w];
            arcEnd = [op.offset + w, 0];
            sweep = 0;
            break;
          case "W":
            hinge = [0, op.offset + w];
            leafEnd = [w, op.offset + w];
            arcEnd = [0, op.offset];
            sweep = 0;
            break;
          case "E":
            hinge = [room.width, op.offset];
            leafEnd = [room.width - w, op.offset];
            arcEnd = [room.width, op.offset + w];
            sweep = 0;
            break;
        }
        return (
          <g key={op.id}>
            <rect x={r.x} y={r.y} width={r.w} height={r.h} fill="var(--plan-paper)" />
            {op.type === "door" && op.swing !== "none" && (
              <>
                <line x1={hinge[0]} y1={hinge[1]} x2={leafEnd[0]} y2={leafEnd[1]} stroke="var(--plan-wall)" strokeWidth={22} strokeLinecap="round" />
                <path
                  d={`M${leafEnd[0]},${leafEnd[1]} A${w},${w} 0 0 ${sweep} ${arcEnd[0]},${arcEnd[1]}`}
                  fill="none"
                  stroke="var(--plan-dim)"
                  strokeWidth={10}
                  strokeDasharray="40 30"
                />
              </>
            )}
          </g>
        );
      })}
      {room.services?.water && (() => {
        const [x, y] = servicePoint(room, room.services.water.wall, room.services.water.offset);
        return <circle cx={x} cy={y} r={45} fill="#3a8fe0" stroke="white" strokeWidth={14} />;
      })()}
      {room.services?.gas && (() => {
        const [x, y] = servicePoint(room, room.services.gas.wall, room.services.gas.offset);
        return <circle cx={x} cy={y} r={45} fill="#e0a13a" stroke="white" strokeWidth={14} />;
      })()}
    </g>
  );
}

function Dimensions({ room }: { room: Room }) {
  const y = -WALL_T - 260;
  const x = -WALL_T - 260;
  const tick = 60;
  const style = { stroke: "var(--plan-dim)", strokeWidth: 10 };
  return (
    <g fontSize={110} fill="var(--plan-dim)" fontWeight={500} style={{ fontFamily: "var(--font-ui)" }}>
      <line x1={0} x2={room.width} y1={y} y2={y} {...style} />
      <line x1={0} x2={0} y1={y - tick} y2={y + tick} {...style} />
      <line x1={room.width} x2={room.width} y1={y - tick} y2={y + tick} {...style} />
      <text x={room.width / 2} y={y - 50} textAnchor="middle">{metres(room.width)}</text>
      <line y1={0} y2={room.depth} x1={x} x2={x} {...style} />
      <line y1={0} y2={0} x1={x - tick} x2={x + tick} {...style} />
      <line y1={room.depth} y2={room.depth} x1={x - tick} x2={x + tick} {...style} />
      <text x={x - 50} y={room.depth / 2} textAnchor="middle" transform={`rotate(-90 ${x - 50} ${room.depth / 2})`}>
        {metres(room.depth)}
      </text>
    </g>
  );
}

function Compass({ room }: { room: Room }) {
  const cx = room.width + WALL_T + 330;
  const cy = -WALL_T - 200;
  return (
    <g transform={`translate(${cx} ${cy})`} fill="var(--plan-dim)">
      <path d="M0,-120 L55,60 L0,25 L-55,60 Z" />
      <text y={170} textAnchor="middle" fontSize={100} fontWeight={600} style={{ fontFamily: "var(--font-ui)" }}>
        N
      </text>
    </g>
  );
}

function fillFor(item: PlacedItem) {
  if (item.kind === "island") return ["var(--plan-island)", "var(--plan-island-stroke)"];
  if (item.layer === "wall") return ["transparent", "var(--plan-wallunit)"];
  if (item.layer === "tall") return ["var(--plan-tall)", "var(--plan-base-stroke)"];
  if (item.kind === "appliance") return ["var(--plan-appliance)", "var(--plan-appliance-stroke)"];
  return ["var(--plan-base)", "var(--plan-base-stroke)"];
}

function ItemShape({
  item,
  severity,
  onHover,
  wrap,
}: {
  item: PlacedItem;
  severity?: Severity;
  onHover: (h: { x: number; y: number } | null) => void;
  wrap: React.RefObject<HTMLDivElement | null>;
}) {
  const [fill, stroke] = fillFor(item);
  const isWall = item.layer === "wall";
  const inset = isWall ? 0 : 8;
  const w = item.w - inset * 2;
  const d = item.d - inset * 2;
  const issueStroke = severity === "blocker" ? "var(--danger)" : severity === "warning" ? "var(--warn)" : undefined;
  const fromWall = { N: [0, -300], S: [0, 300], W: [-300, 0], E: [300, 0] }[item.wall ?? "N"] ?? [0, -300];

  const hover = (e: React.PointerEvent) => {
    const r = wrap.current?.getBoundingClientRect();
    if (r) onHover({ x: e.clientX - r.left, y: e.clientY - r.top });
  };

  return (
    <motion.g
      initial={{ opacity: 0, x: item.x + inset + fromWall[0], y: item.y + inset + fromWall[1] }}
      animate={{ opacity: 1, x: item.x + inset, y: item.y + inset }}
      exit={{ opacity: 0, scale: 0.9 }}
      transition={spring}
      onPointerMove={hover}
      onPointerLeave={() => onHover(null)}
      className="cursor-pointer"
    >
      {issueStroke && (
        <motion.rect
          x={-40}
          y={-40}
          rx={60}
          width={w + 80}
          height={d + 80}
          animate={{ opacity: [0.35, 0.8, 0.35] }}
          transition={{ duration: 1.8, repeat: Infinity }}
          fill="none"
          stroke={issueStroke}
          strokeWidth={26}
        />
      )}
      <rect
        rx={isWall ? 10 : 22}
        width={w}
        height={d}
        fill={fill}
        stroke={stroke}
        strokeWidth={isWall ? 14 : 12}
        strokeDasharray={isWall ? "50 30" : undefined}
        fillOpacity={isWall ? 0 : 1}
      />
      {!isWall && <FrontEdge item={item} w={w} d={d} />}
      <Glyph item={item} w={w} d={d} />
    </motion.g>
  );
}

function FrontEdge({ item, w, d }: { item: PlacedItem; w: number; d: number }) {
  if (item.kind === "island") return null;
  const t = 26;
  const r = { S: [0, d - t, w, t], N: [0, 0, w, t], E: [w - t, 0, t, d], W: [0, 0, t, d] }[item.facing];
  return <rect x={r[0]} y={r[1]} width={r[2]} height={r[3]} fill="var(--plan-base-stroke)" opacity={0.35} />;
}

function Glyph({ item, w, d }: { item: PlacedItem; w: number; d: number }) {
  const cx = w / 2;
  const cy = d / 2;
  const s = Math.min(w, d);
  const glyphs = [];
  if (hasCategory(item.appliances, "hob", "range_cooker")) {
    const r = s * 0.13;
    const dx = Math.min(w, d * 1.4) * 0.2;
    const dy = s * 0.2;
    for (const [ox, oy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      glyphs.push(
        <circle key={`b${ox}${oy}`} cx={cx + ox * dx} cy={cy + oy * dy} r={r} fill="none" stroke="var(--plan-appliance-stroke)" strokeWidth={14} />,
      );
    }
  }
  if (hasCategory(item.appliances, "sink")) {
    const bw = Math.min(w, d) * 0.62;
    glyphs.push(
      <rect key="sink" x={cx - bw * 0.62} y={cy - bw * 0.42} width={bw * 1.24} height={bw * 0.84} rx={60} fill="var(--plan-appliance)" stroke="var(--plan-appliance-stroke)" strokeWidth={14} />,
      <circle key="drain" cx={cx} cy={cy} r={24} fill="var(--plan-appliance-stroke)" />,
    );
  }
  if (item.kind === "extractor") {
    glyphs.push(
      <path key="x" d={`M0,0 L${w},${d} M${w},0 L0,${d}`} stroke="var(--plan-wallunit)" strokeWidth={10} opacity={0.6} />,
    );
  }
  const code = shortCode(item);
  const fontSize = Math.max(70, Math.min(120, s * 0.22));
  const showText = s >= 280 && !hasCategory(item.appliances, "hob", "range_cooker", "sink") && item.layer !== "wall";
  return (
    <g pointerEvents="none">
      {glyphs}
      {showText && (
        <text x={cx} y={cy + fontSize * 0.35} textAnchor="middle" fontSize={fontSize} fontWeight={600}
          fill="var(--ink-2)" style={{ fontFamily: "var(--font-ui)" }}>
          {code}
        </text>
      )}
    </g>
  );
}

function shortCode(item: PlacedItem) {
  if (hasCategory(item.appliances, "fridge_freezer")) return "FF";
  if (hasCategory(item.appliances, "dishwasher")) return "DW";
  if (hasCategory(item.appliances, "wine_cooler")) return "WC";
  if (hasCategory(item.appliances, "washing_machine")) return "WM";
  if (item.kind === "island") return "Island";
  if (item.kind === "tall") return "Larder";
  if (item.kind === "drawer") return "≡";
  if (item.kind === "corner_base") return "◸";
  return "";
}

function WorkTriangle({ points, total }: { points: [number, number][]; total: number }) {
  const d = `M${points.map((p) => p.join(",")).join(" L")} Z`;
  const [cx, cy] = [points.reduce((a, p) => a + p[0], 0) / 3, points.reduce((a, p) => a + p[1], 0) / 3];
  return (
    <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} pointerEvents="none">
      <motion.path
        d={d}
        fill="var(--warn)"
        fillOpacity={0.08}
        stroke="var(--warn)"
        strokeWidth={16}
        strokeDasharray="60 40"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1.2, ease: "easeInOut" }}
      />
      {points.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={42} fill="var(--warn)" stroke="white" strokeWidth={14} />
      ))}
      <text x={cx} y={cy} textAnchor="middle" fontSize={100} fontWeight={600} fill="var(--warn)"
        style={{ fontFamily: "var(--font-ui)" }}>
        {metres(total)}
      </text>
    </motion.g>
  );
}

function ItemTooltip({ hover }: { hover: NonNullable<Hover> }) {
  const { item } = hover;
  const size = `${item.layer === "wall" || item.wall === "N" || item.wall === "S" || !item.wall ? item.w : item.d} mm wide`;
  return (
    <div className="pointer-events-none absolute z-20" style={{ left: hover.x + 14, top: hover.y + 14 }}>
      <div className="glass glass-strong rounded-2xl px-3 py-2 text-[12px] shadow-lg">
        <div className="font-semibold capitalize">{item.label}</div>
        <div className="text-ink-3">
          {item.id} · {size} · {item.layer}
        </div>
        {item.appliances.length > 0 && (
          <div className="mt-1 flex flex-wrap gap-1">
            {item.appliances.map((s) => (
              <span key={s} className="rounded-full bg-accent-soft px-1.5 py-0.5 text-[10px] font-medium text-accent">
                {CATEGORY_LABEL[categoryOf(s)] ?? s} · {s}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function Legend() {
  const rows = [
    ["var(--plan-base)", "var(--plan-base-stroke)", "Base"],
    ["var(--plan-tall)", "var(--plan-base-stroke)", "Tall"],
    ["var(--plan-appliance)", "var(--plan-appliance-stroke)", "Appliance"],
    ["var(--plan-island)", "var(--plan-island-stroke)", "Island"],
    ["transparent", "var(--plan-wallunit)", "Wall unit"],
  ];
  return (
    <div className="glass absolute bottom-3 left-3 hidden items-center gap-3 rounded-full px-3.5 py-1.5 text-[11px] text-ink-2 sm:flex">
      {rows.map(([f, s, label]) => (
        <span key={label} className="flex items-center gap-1.5">
          <span
            className={clsx("inline-block h-2.5 w-3.5 rounded-[4px] border", label === "Wall unit" && "border-dashed")}
            style={{ background: f, borderColor: s }}
          />
          {label}
        </span>
      ))}
    </div>
  );
}

function EmptyPlan() {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 p-8 text-center">
      <motion.svg
        viewBox="0 0 200 150"
        className="w-56 opacity-60"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 0.6, scale: 1 }}
        transition={{ duration: 0.8 }}
      >
        <motion.path
          d="M10 10 H190 V140 H10 Z M10 10 V140"
          fill="none"
          stroke="var(--ink-3)"
          strokeWidth={3}
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 1.6, ease: "easeInOut" }}
        />
        <motion.path
          d="M10 10 H130 V32 H32 V110 H10 M75 80 H145 V104 H75 Z"
          fill="var(--accent-soft)"
          stroke="var(--accent)"
          strokeWidth={2.5}
          strokeLinejoin="round"
          initial={{ pathLength: 0, fillOpacity: 0 }}
          animate={{ pathLength: 1, fillOpacity: 1 }}
          transition={{ duration: 1.8, delay: 0.6, ease: "easeInOut" }}
        />
      </motion.svg>
      <div>
        <p className="text-[15px] font-semibold tracking-tight">Your kitchen will appear here</p>
        <p className="mt-1 max-w-xs text-[13px] text-ink-3">
          Tell Kit your room size, where the window and door are, your budget and your style.
        </p>
      </div>
    </div>
  );
}
