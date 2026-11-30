# FreshScan AI - Smart Grocery Intelligence

Grocery detection, inventory, expiry and freshness tracking.
Backend: FastAPI + SQLAlchemy + SQLite + YOLOv8 (optional Gemini). Frontend: Next.js 14 + TypeScript + Tailwind + Recharts.
Currency: PKR. All seeded data is marked DEMO. Prices are estimates, not live market prices.

## Run
- Backend: `scripts\run_backend.ps1` (http://localhost:8002/docs)
- Frontend: `scripts\run_frontend.ps1` (http://localhost:3002)
- Tests: `scripts\test_backend.ps1`

## Folder structure
- `backend/app/api` - dashboard, inventory, products, notifications, system, detection, shopping, expiry, freshness, barcode, waste, prices, nutrition, recipes, assistant, analytics
- `backend/app/detection` (YOLO), `backend/app/ai` (Gemini), `models`, `schemas`, `services`, `database`
- `backend/tests` - pytest (test_api, test_detection, test_multi, test_phase3, test_phase5)
- `frontend/app` pages, `frontend/components`, `frontend/lib`, `frontend/hooks`, `frontend/types`
- `models/` YOLO weights, `scripts/` PowerShell helpers

## Progress
| Phase | Scope | Status |
|---|---|---|
| 1 | Dashboard, Inventory list, Products, Notifications, Settings, demo seed | Done |
| 2 | AI Scanner, Live Camera, Scan History, YOLO + optional Gemini, ScanReview | Done (tests + tsc pass) |
| 3 | Inventory add/edit, Shopping List, Expiry Tracker, Freshness, Barcode | Done |
| 4 | Waste, Prices, Nutrition, Recipes, AI Assistant | Done |
| 5 | Analytics and Reports | Done |

## Step log
- Step 0 - Project audit. Phase 1 and 2 verified: backend tests pass, frontend typecheck clean. Fixed docs: backend port is 8002.
- Step 1 - Phase 3.
  - Backend: `/api/shopping-lists` (lists, items, purchased flag, budget, low-stock suggestions), `/api/expiry` (list with summary, set date with history record), `/api/freshness` (date-based estimate), `/api/barcode/{code}` (local catalog lookup with check-digit validation).
  - Frontend: Inventory add/edit form, Shopping List, Expiry Tracker (list and calendar), Freshness, Barcode pages. Sidebar phase badge moved to 3.
  - Honest limits: OCR is not installed (expiry dates are manual). Freshness is estimated from dates, not from images. Camera barcode scanning needs a browser with BarcodeDetector; manual entry always works.

- Step 2 - Phase 4.
  - Backend: /api/waste (summary, log waste, expired-at-risk, tips), /api/prices (spending, budget, price changes, product history), /api/nutrition (approximate per-100g table, inventory overview), /api/recipes (offline matching, optional Gemini), /api/assistant (rule-based answers from real data, optional Gemini, chat history table).
  - Frontend: Waste, Prices, Nutrition, Recipes and Assistant pages. Sidebar phase badge moved to 4.
  - Honest limits: nutrition values are approximate typical values, not package labels. Recipes are matched by product name only. Gemini features are opt-in and show a privacy note.

- Step 3 - Phase 5.
  - Backend: /api/analytics (period vs previous period of the same length: spending, purchases, waste, consumption, scans; category comparison; top products; trend) and /api/analytics/export/csv (spending, waste, consumption, inventory snapshot) with spreadsheet-formula protection.
  - Frontend: Analytics and Reports page with presets, custom range (max 366 days), comparison cards, CSV export buttons and a print-friendly view. All sidebar phase badges removed.
  - Honest limit: report numbers include DEMO records until you reset or replace them in Settings.

- Step 4 - Cleanup and verify.
  - Removed pasted terminal output from README, updated folder structure and test list.
  - Fixed stale dashboard subtitle ("Real detection arrives in Phase 2").
  - Verified: backend tests pass, frontend typecheck clean. The `npm notice` message is only an npm update notice, not an error.

- Step 5 - Smoke test.
  - Added `backend/tests/test_smoke_all.py` (calls every GET endpoint, fails on any 500) and `scripts/smoke_all.ps1` (smoke test + page list + `next build`).
  - Run: `scripts\smoke_all.ps1`

- Step 5b - Build fix. `next build` failed with "Cannot find module for page: /assistant" because of a stale `.next` cache. Fix: delete `frontend/.next` and build again. Do not run `npm run build` while the dev server is running. Smoke test (21 GET endpoints) and build (22 pages) pass.
- Step 6 - Real data (started). Database backups go to `backups/`. Next: CSV import for inventory and a simpler demo reset.

- Step 7 - CSV import and demo clear.
  - Backend: `/api/data/csv-template`, `/api/data/import-csv` (dry_run option, max 2000 rows, 2 MB), `/api/data/summary`, `/api/data/clear-demo?confirm=true` (removes DEMO rows, keeps your real data; demo products still used by real records are kept).
  - Frontend: `/import` page (template download, check only, import, clear demo data) and sidebar link.
  - Tests: `backend/tests/test_data_tools.py` (in-memory database, real database untouched). Backup helper: `scripts\backup_db.ps1`.
  - After clearing demo data do not press Reset demo data in Settings, it adds demo data again.
  - Frontend dev server runs on port 3002 (see `scripts\run_frontend.ps1`). Do not run `npm run build` while it is running.

- Step 8 - OCR expiry dates.
  - Needs Tesseract (`winget install -e --id UB-Mannheim.TesseractOCR`) and `pip install pytesseract`. Optional env var `TESSERACT_CMD` for a custom path.
  - Backend: `/api/ocr/status`, `/api/ocr/expiry-date` (photo to date suggestions, saves nothing), `/api/ocr/apply` (saves a confirmed date to an inventory item with an `ocr` history record).
  - Frontend: `/ocr-expiry` page and sidebar link.
  - Honest limit: OCR can misread curved, embossed or dot-matrix prints. Always check the suggested date before saving. Day/month order is read as day first (31/12/2026).

## Next steps
1. Click through every page once and note anything odd.
2. Try OCR: open /ocr-expiry, take a photo of a label, check the date and save.
3. Replace DEMO data: open /import, import your CSV (use Check only first), then click Clear demo data.
