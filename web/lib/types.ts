/** Mirrors agent/kitchen/models.py (all dimensions in mm, money in GBP). */

export type Wall = "N" | "E" | "S" | "W";
export type Layer = "base" | "wall" | "tall";
export type Severity = "blocker" | "warning" | "info";

export interface Opening {
  id: string;
  type: "door" | "window" | "opening";
  wall: Wall;
  offset: number;
  width: number;
  height?: number;
  sill_height?: number;
  swing?: "in" | "out" | "none";
}

export interface ServicePoint {
  wall: Wall;
  offset: number;
}

export interface Room {
  width: number;
  depth: number;
  height: number;
  openings: Opening[];
  services: { water?: ServicePoint | null; gas?: ServicePoint | null; extraction_wall?: Wall | null };
}

export interface Zone {
  name: string;
  location: string;
  notes?: string;
}

export interface Brief {
  household?: string;
  cooks?: number;
  cooking_style?: string;
  style?: string;
  palette?: string[];
  layout_type?: string;
  budget_gbp?: number | null;
  door_range?: string | null;
  worktop?: string | null;
  must_haves?: string[];
  nice_to_haves?: string[];
  constraints?: string[];
  zones?: Zone[];
  budget_split?: Record<string, number>;
}

export interface PlacedItem {
  id: string;
  kind: string;
  label: string;
  layer: Layer;
  x: number;
  y: number;
  w: number;
  d: number;
  height: number;
  facing: Wall;
  wall: Wall | null;
  run_id: string | null;
  appliances: string[];
}

export interface QCIssue {
  rule: string;
  severity: Severity;
  message: string;
  item_ids: string[];
  suggestion?: string;
}

export interface QCReport {
  score: number;
  issues: QCIssue[];
  work_triangle?: [number, number][] | null;
  work_triangle_mm?: number | null;
}

export interface QuoteLine {
  category: "cabinets" | "worktops" | "appliances" | "labour" | "extras";
  description: string;
  qty: number;
  unit_price: number;
  total: number;
  sku?: string | null;
}

export interface Quote {
  tier: string;
  door_range: string;
  worktop: string;
  lines: QuoteLine[];
  subtotal: number;
  vat: number;
  total: number;
  notes: string[];
}

export interface KitchenDesign {
  room?: Room | null;
  brief?: Brief | null;
  items?: PlacedItem[];
  appliances?: { sku: string; role: string; reason?: string }[];
  qc?: QCReport | null;
  quote?: Quote | null;
  version?: number;
}

export interface Todo {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface ApprovalRequest {
  type: "approval";
  title: string;
  summary: string;
  options: string[];
}

export type KitchenState = {
  messages: unknown[];
  design?: KitchenDesign;
  todos?: Todo[];
};
