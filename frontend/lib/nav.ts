import {
  LayoutDashboard, ScanLine, Video, Boxes, Package, Leaf, CalendarClock, Barcode, ShoppingCart, ChefHat,
  Apple, Trash2, BadgeDollarSign, BarChart3, Bot, History, Bell, Settings, Upload, Camera, type LucideIcon,
} from "lucide-react";

export type NavItem = { label: string; href: string; icon: LucideIcon; phase: number };

export const BUILT_PHASE = 5;

export const NAV: NavItem[] = [
  { label: "Dashboard", href: "/", icon: LayoutDashboard, phase: 1 },
  { label: "AI Grocery Scanner", href: "/scanner", icon: ScanLine, phase: 2 },
  { label: "Live Camera Detection", href: "/live-camera", icon: Video, phase: 2 },
  { label: "Grocery Inventory", href: "/inventory", icon: Boxes, phase: 1 },
  { label: "Product Catalog", href: "/products", icon: Package, phase: 1 },
  { label: "Freshness Intelligence", href: "/freshness", icon: Leaf, phase: 3 },
  { label: "Expiry Tracker", href: "/expiry", icon: CalendarClock, phase: 3 },
  { label: "Barcode Scanner", href: "/barcode", icon: Barcode, phase: 3 },
  { label: "Shopping List", href: "/shopping-list", icon: ShoppingCart, phase: 3 },
  { label: "AI Recipe Studio", href: "/recipes", icon: ChefHat, phase: 4 },
  { label: "Nutrition Intelligence", href: "/nutrition", icon: Apple, phase: 4 },
  { label: "Food Waste Intelligence", href: "/waste", icon: Trash2, phase: 4 },
  { label: "Price Intelligence", href: "/prices", icon: BadgeDollarSign, phase: 4 },
  { label: "Analytics & Reports", href: "/analytics", icon: BarChart3, phase: 5 },
  { label: "AI Assistant", href: "/assistant", icon: Bot, phase: 4 },
  { label: "Scan History", href: "/history", icon: History, phase: 2 },
  { label: "Notifications", href: "/notifications", icon: Bell, phase: 1 },
  { label: "Import Data", href: "/import", icon: Upload, phase: 1 },
  { label: "Scan Expiry (OCR)", href: "/ocr-expiry", icon: Camera, phase: 3 },
  { label: "Settings", href: "/settings", icon: Settings, phase: 1 },
];