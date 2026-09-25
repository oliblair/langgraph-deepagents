"use client";

import clsx from "clsx";
import { motion, type HTMLMotionProps } from "motion/react";
import { forwardRef, useCallback, type PointerEvent, type ReactNode } from "react";

/** Tracks the pointer so the specular highlight follows it. */
function useSpecular() {
  return useCallback((e: PointerEvent<HTMLElement>) => {
    const el = e.currentTarget;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - r.left}px`);
    el.style.setProperty("--my", `${e.clientY - r.top}px`);
  }, []);
}

type PanelProps = HTMLMotionProps<"div"> & { strong?: boolean; lens?: boolean };

export const GlassPanel = forwardRef<HTMLDivElement, PanelProps>(function GlassPanel(
  { className, strong, lens, onPointerMove, ...props },
  ref,
) {
  const specular = useSpecular();
  return (
    <motion.div
      ref={ref}
      onPointerMove={(e) => {
        specular(e);
        onPointerMove?.(e);
      }}
      className={clsx("glass", strong && "glass-strong", lens && "glass-lens", className)}
      {...props}
    />
  );
});

type ButtonProps = HTMLMotionProps<"button"> & {
  variant?: "glass" | "tint" | "ghost";
  size?: "sm" | "md" | "icon";
};

export const GlassButton = forwardRef<HTMLButtonElement, ButtonProps>(function GlassButton(
  { className, variant = "glass", size = "md", onPointerMove, ...props },
  ref,
) {
  const specular = useSpecular();
  return (
    <motion.button
      ref={ref}
      whileHover={{ scale: 1.03 }}
      whileTap={{ scale: 0.96 }}
      transition={{ type: "spring", stiffness: 500, damping: 30 }}
      onPointerMove={(e) => {
        specular(e);
        onPointerMove?.(e);
      }}
      className={clsx(
        "inline-flex items-center justify-center gap-1.5 rounded-full font-medium select-none",
        "disabled:opacity-40 disabled:pointer-events-none focus-visible:outline-2 focus-visible:outline-accent",
        variant === "glass" && "glass text-ink",
        variant === "tint" && "glass-tint",
        variant === "ghost" && "text-ink-2 hover:bg-hairline",
        size === "sm" && "h-8 px-3 text-[13px]",
        size === "md" && "h-10 px-4 text-sm",
        size === "icon" && "h-10 w-10",
        className,
      )}
      {...props}
    />
  );
});

export function GlassPill({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={clsx(
        "glass inline-flex h-6 items-center gap-1 rounded-full px-2.5 text-[11px] font-medium text-ink-2",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  className,
}: {
  options: { value: T; label: ReactNode; disabled?: boolean }[];
  value: T;
  onChange: (v: T) => void;
  className?: string;
}) {
  return (
    <div className={clsx("relative flex rounded-full bg-hairline p-1", className)} role="tablist">
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={o.value === value}
          disabled={o.disabled}
          onClick={() => onChange(o.value)}
          className={clsx(
            "relative z-10 h-7 rounded-full px-3.5 text-[13px] font-medium transition-colors",
            o.value === value ? "text-ink" : "text-ink-3 hover:text-ink-2",
            o.disabled && "cursor-not-allowed opacity-50",
          )}
        >
          {o.value === value && (
            <motion.span
              layoutId="segmented-thumb"
              className="glass glass-strong absolute inset-0 -z-10 rounded-full"
              transition={{ type: "spring", stiffness: 420, damping: 34 }}
            />
          )}
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function SectionTitle({ icon, children, aside }: { icon?: ReactNode; children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="flex items-center gap-2 text-[13px] font-semibold tracking-tight text-ink-2">
        {icon}
        {children}
      </h2>
      {aside}
    </div>
  );
}
