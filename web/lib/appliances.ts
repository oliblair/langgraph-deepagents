/** Appliance category from a mock-catalogue SKU prefix (see agent/kitchen/data/appliances.json). */
const PREFIX: Record<string, string> = {
  HB: "hob",
  OV: "oven",
  RC: "range_cooker",
  EX: "extractor",
  FF: "fridge_freezer",
  DW: "dishwasher",
  SK: "sink",
  TP: "tap",
  WC: "wine_cooler",
  WM: "washing_machine",
  WD: "washing_machine",
};

export const categoryOf = (sku: string) => PREFIX[sku.slice(0, 2)] ?? "appliance";

export const hasCategory = (skus: string[], ...cats: string[]) => skus.some((s) => cats.includes(categoryOf(s)));

export const CATEGORY_LABEL: Record<string, string> = {
  hob: "Hob",
  oven: "Oven",
  range_cooker: "Range cooker",
  extractor: "Extractor",
  fridge_freezer: "Fridge freezer",
  dishwasher: "Dishwasher",
  sink: "Sink",
  tap: "Tap",
  wine_cooler: "Wine cooler",
  washing_machine: "Laundry",
};
