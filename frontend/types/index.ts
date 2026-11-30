export type Point = { label: string; value: number };

export type InventoryItem = {
  id: number; product_id: number; name: string; brand: string | null; sku: string; barcode: string | null;
  category: string | null; category_id: number; unit: string; quantity: number; min_quantity: number;
  purchase_price: number; estimated_price: number; purchase_date: string | null; expiry_date: string | null;
  days_left: number | null; location: string; status: string; data_source: string; is_demo: boolean; created_at: string;
};

export type Paged<T> = { items: T[]; total: number; page: number; page_size: number; pages: number };

export type Product = {
  id: number; name: string; sku: string; barcode: string | null; brand: string | null; unit: string;
  category: string | null; category_id: number; est_market_price: number; is_demo: boolean;
};

export type Category = { id: number; name: string; color: string; icon: string; product_count: number };

export type Kpis = {
  total_items: number; total_categories: number; fresh_items: number; expiring_soon: number; expired_items: number;
  low_stock_items: number; out_of_stock_items: number; total_scans: number; estimated_value: number;
  spending: number; waste_cost: number; waste_percentage: number;
};

export type DashboardData = {
  range: { start: string; end: string };
  kpis: Kpis;
  charts: {
    inventory_overview: Point[]; category_distribution: Point[]; freshness_distribution: Point[];
    weekly_consumption: Point[]; spending_trend: Point[]; monthly_spending: Point[]; expiry_trends: Point[];
    top_products: Point[]; waste_analysis: Point[];
  };
  lists: {
    recent_scans: { id: number; source: string; image_count: number; detected_count: number; avg_confidence: number; model_name: string; created_at: string; is_demo: boolean }[];
    recent_items: InventoryItem[]; expiring_soon: InventoryItem[]; low_stock: InventoryItem[];
    purchase_history: { id: number; product: string; quantity: number; unit_price: number; total: number; store: string | null; purchased_at: string }[];
    recent_activity: { id: number; type: string; product: string; quantity: number; note: string | null; created_at: string }[];
    recommendations: { level: "info" | "warning" | "critical"; title: string; detail: string; source: string }[];
  };
  meta: { has_demo_data: boolean; generated_at: string };
};

export type NotificationRow = {
  id: number; type: string; title: string; message: string; is_read: boolean; is_demo: boolean; created_at: string;
};
export type NotificationsResponse = { items: NotificationRow[]; total: number; unread: number; page: number; page_size: number };

export type SettingsData = { currency: string; units: "metric" | "imperial"; detection_threshold: number };

export type Health = {
  status: string; database: string; database_url_type: string;
  counts: { products: number; inventory_items: number }; demo_items: number;
  ai: { yolo_detection: string; ocr: string; gemini_key_configured: boolean };
};
export type DetResult = {
  id: number; image_id: number | null; label: string; raw_label: string; confidence: number | null;
  box: number[] | null; category: string | null; product_id: number | null;
  status: "detected" | "rejected" | "confirmed"; is_manual: boolean;
};
export type ScanImg = { id: number; width: number; height: number; original_url: string; annotated_url: string };
export type ScanDetail = {
  id: number; source: string; status: string; model_name: string; image_count: number; detected_count: number;
  avg_confidence: number; created_at: string; is_demo: boolean; images: ScanImg[]; results: DetResult[];
  message?: string | null;
};
export type ScanListItem = {
  id: number; source: string; status: string; model_name: string; image_count: number; detected_count: number;
  avg_confidence: number; created_at: string; is_demo: boolean; has_images: boolean;
};
export type DetStatus = {
  available: boolean; reason: string | null; model_name: string; weights_path: string; device: string;
  load_error: string | null; threshold: number; max_upload_mb: number; max_files: number; gemini: { configured: boolean; model: string };
  supported_classes: { raw: string; label: string; category: string }[];
};
export type FrameResult = {
  available: boolean; message: string | null; width: number; height: number; ignored_objects: number;
  detections: { label: string; category: string; confidence: number; box: number[] }[];
};

export type ExpiryResponse = {
  summary: { total: number; expired: number; today: number; week: number; month: number; missing: number };
  items: InventoryItem[];
};
export type FreshItem = {
  id: number; name: string; category: string | null; location: string; score: number;
  level: "fresh" | "use_soon" | "use_now" | "expired"; days_left: number; shelf_days: number;
  expiry_date: string; tip: string;
};
export type FreshResponse = { basis: string; summary: Record<string, number>; items: FreshItem[] };
export type BarcodeResult = {
  code: string; valid_checksum: boolean; found: boolean; product: Product | null;
  inventory: { id: number; quantity: number; unit: string; location: string; expiry_date: string | null }[];
};
export type ShopItem = {
  id: number; list_id: number; product_id: number; name: string; unit: string; category: string | null;
  quantity: number; est_price: number; purchased: boolean;
};
export type ShopList = {
  id: number; name: string; is_demo: boolean; created_at: string; items: ShopItem[];
  item_count: number; done_count: number; total_est: number; remaining_est: number;
};
export type WasteResponse = {
  period_days: number;
  summary: { total_cost: number; total_records: number; spending: number; percentage: number };
  by_category: Point[]; by_reason: Point[]; monthly: Point[];
  top_products: { name: string; quantity: number; cost: number; count: number }[];
  recent: { id: number; product: string; quantity: number; unit: string; cost: number; reason: string; created_at: string; is_demo: boolean }[];
  at_risk: { id: number; name: string; quantity: number; unit: string; days_left: number; est_cost: number }[];
  tips: string[];
};
export type PricesResponse = {
  period_days: number; total_spent: number; by_category: Point[]; by_store: Point[]; monthly: Point[];
  top_products: { name: string; spent: number; quantity: number; purchases: number }[];
  price_changes: { product_id: number; name: string; first: number; last: number; change_pct: number }[];
  budget: { monthly_budget: number; spent_this_month: number; remaining: number; percent: number; status: "not_set" | "ok" | "warning" | "over" };
  note: string;
};
export type PriceHistory = {
  product: { id: number; name: string; unit: string; est_market_price: number };
  history: { date: string; unit_price: number; quantity: number; store: string | null }[];
};
export type NutriFood = { key: string; name: string; kcal: number; protein: number; carbs: number; fat: number };
export type NutriFoods = { basis: string; items: NutriFood[] };
export type NutriInventory = {
  basis: string;
  summary: { estimated_items: number; total_items: number; kcal: number; protein_g: number; carbs_g: number; fat_g: number; days_of_energy: number };
  items: { id: number; name: string; grams: number; kcal: number; protein_g: number; carbs_g: number; fat_g: number }[];
  unknown: string[];
};
export type RecipeOut = {
  id: string; name: string; cuisine: string; time_min: number; servings: number; match: number;
  have: string[]; missing: string[]; uses_expiring: string[]; steps: string[];
};
export type RecipesResponse = { gemini_configured: boolean; basis: string; pantry_count: number; items: RecipeOut[] };
export type ChatMsg = { id: number; role: "user" | "assistant"; text: string; source: string; created_at: string };
export type ChatHistory = { gemini_configured: boolean; items: ChatMsg[] };
export type Metric = { current: number; previous: number; change_pct: number | null };
export type AnalyticsResponse = {
  range: { start: string; end: string; days: number }; previous: { start: string; end: string };
  metrics: Record<"spending" | "purchases" | "waste_cost" | "waste_records" | "consumed_units" | "scans", Metric>;
  spending_trend: Point[];
  category_compare: { label: string; current: number; previous: number; change_pct: number | null }[];
  top_products: { name: string; spent: number; quantity: number }[];
  waste_by_category: Point[]; basis: string; generated_at: string;
};