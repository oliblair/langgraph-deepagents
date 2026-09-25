"use client";

import clsx from "clsx";
import { ArrowUp, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { GlassButton } from "@/components/glass/Glass";

export function Composer({
  onSend,
  onStop,
  busy,
  disabled,
  placeholder = "Describe your kitchen…",
}: {
  onSend: (text: string) => void;
  onStop: () => void;
  busy: boolean;
  disabled?: boolean;
  placeholder?: string;
}) {
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [text]);

  const submit = () => {
    const t = text.trim();
    if (!t || busy || disabled) return;
    onSend(t);
    setText("");
  };

  return (
    <div className="glass glass-strong glass-lens flex items-end gap-2 rounded-[26px] p-1.5 pl-4">
      <textarea
        ref={ref}
        rows={1}
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
        placeholder={placeholder}
        className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent py-2.5 text-[14px] leading-5 outline-none placeholder:text-ink-3"
      />
      {busy ? (
        <GlassButton size="icon" variant="glass" onClick={onStop} aria-label="Stop">
          <Square className="h-3.5 w-3.5 fill-current" />
        </GlassButton>
      ) : (
        <GlassButton
          size="icon"
          variant="tint"
          onClick={submit}
          aria-label="Send"
          className={clsx(!text.trim() && "opacity-50")}
        >
          <ArrowUp className="h-4 w-4" strokeWidth={2.5} />
        </GlassButton>
      )}
    </div>
  );
}
