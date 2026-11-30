export type Tone = "green" | "amber" | "orange" | "red" | "blue" | "purple" | "gray";

export const STATUS: Record<string, { label: string; tone: Tone }> = {
  in_stock: { label: "In Stock", tone: "green" },
  low_stock: { label: "Low Stock", tone: "amber" },
  out_of_stock: { label: "Out of Stock", tone: "red" },
  expiring_soon: { label: "Expiring Soon", tone: "orange" },
  expired: { label: "Expired", tone: "red" },
};

export const SOURCE: Record<string, { label: string; tone: Tone }> = {
  demo: { label: "DEMO", tone: "purple" },
  manual: { label: "Manual", tone: "gray" },
  detected: { label: "Detected", tone: "blue" },
  ocr: { label: "OCR", tone: "blue" },
};