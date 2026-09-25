import { Calculator, ChefHat, ClipboardList, LayoutGrid, ShieldCheck, Sparkles, type LucideIcon } from "lucide-react";

export interface AgentMeta {
  id: string;
  name: string;
  role: string;
  icon: LucideIcon;
  hue: string;
}

export const ORCHESTRATOR: AgentMeta = {
  id: "kitchen_designer",
  name: "Kit",
  role: "Lead designer",
  icon: Sparkles,
  hue: "#2f6f5e",
};

export const SPECIALISTS: AgentMeta[] = [
  { id: "design_planner", name: "Planner", role: "Brief, zones and style", icon: ClipboardList, hue: "#7a5cc7" },
  { id: "appliance_expert", name: "Appliances", role: "Picks the kit", icon: ChefHat, hue: "#d0782f" },
  { id: "layout_designer", name: "Layout", role: "Places every unit", icon: LayoutGrid, hue: "#2f7fd0" },
  { id: "design_checker", name: "QC", role: "Checks the rules", icon: ShieldCheck, hue: "#2f8a5b" },
  { id: "sales_pricing", name: "Pricing", role: "Builds the quote", icon: Calculator, hue: "#c0457a" },
];

export function agentMeta(id?: string | null): AgentMeta {
  return SPECIALISTS.find((a) => a.id === id) ?? { ...ORCHESTRATOR, id: id ?? "agent", name: id ?? "Agent" };
}
