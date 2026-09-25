const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP", maximumFractionDigits: 0 });

export const money = (n: number | null | undefined) => (n == null ? "–" : gbp.format(n));

export const metres = (mm: number) => `${(mm / 1000).toFixed(mm % 100 === 0 ? 1 : 2)} m`;

/** Text content of a LangGraph message (string or content blocks). */
export function textOf(content: unknown): string {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content
      .map((b) => (typeof b === "string" ? b : b && typeof b === "object" && "text" in b ? String(b.text) : ""))
      .join("");
  }
  return "";
}
