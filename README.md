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

## Detection engines
- **Local YOLO** (YOLOv8, CPU): private, runs on this PC. The pretrained COCO model knows only apple, banana, orange, broccoli, carrot, sandwich, donut, cake, pizza and hot dog. This is a limit of the model, not a bug.
- **Gemini only**: sends the image to Google Gemini (`GEMINI_MODEL`, default `gemini-3.1-flash-lite`). Recognises many fruits, vegetables and packaged goods. Results are AI estimates and can be wrong. Failed calls (503, timeout) are retried 3 times.
- **YOLO + Gemini** (default when a key is set): YOLO boxes and Gemini items are merged. If both see the same object with different names, Gemini's name is used. Objects only Gemini sees are added.
- Setup: put `GEMINI_API_KEY` in `backend\.env` (never commit it). Privacy: Gemini modes send the photo to Google.
- Tips: use photos of 1000 pixels or more, good light, items not stacked. Very small thumbnails lose small items.
- Honest limits: counts and names are not guaranteed. Always review the scan before saving to inventory. A custom YOLO model trained on a grocery dataset would be the next improvement.

## Local AI (YOLO-World) - default scanner mode
- Runs on this PC (CPU), no internet and no billing. Detects about 80 classes: vegetables (tomato, potato, onion, okra, bitter gourd, bottle gourd, ...), fruits and packaged items. The list is in `backend/app/detection/world.py` (`CLASSES`); add one line to add an item.
- Modes: **Local AI** (default), **Basic YOLO** (COCO, about 10 items), **Gemini only** and **Local AI + Gemini** (Gemini needs a key with billing enabled; if Gemini fails, the Local AI result is still kept).
- Weights: `scripts\download_world.ps1` (about 25 MB model plus about 340 MB CLIP text model, first time only). They are not stored in Git.
- First scan after a backend start loads the model (1-3 minutes), later scans take a few seconds.
- Honest limits: open-vocabulary detection can mislabel similar items and miss stacked or small ones. Always review a scan before saving. Accuracy is not yet measured on a labelled test set. Next improvement: train a custom YOLO on a grocery dataset.

## CLIP second stage (accuracy)
- Local AI now works in two steps: YOLO-World finds boxes, then CLIP (open_clip ViT-B/32, runs locally) names each cropped box. Matches below 0.30 are dropped. This fixes mix-ups such as pear detected as bottle gourd.
- If CLIP is not installed the plain YOLO-World labels are used.
- Honest limit: still zero-shot. Hidden or stacked items can be missed, and accuracy has only been checked on a few sample photos, not a labelled test set.

## Technology stack and why it was chosen
| Area | Technology | Why |
|---|---|---|
| Backend API | FastAPI | Fast, automatic OpenAPI docs at /docs, easy request validation |
| Database | SQLite + SQLAlchemy | No server to install, one file, easy demo and backup. SQLAlchemy keeps the code portable to PostgreSQL |
| Validation | Pydantic | Typed request and response models |
| Backend tests | pytest + FastAPI TestClient | Fast tests, in-memory database so real data is never touched |
| Frontend | Next.js 14, TypeScript, Tailwind CSS | File-based pages, type safety (`tsc --noEmit`), quick styling |
| Charts | Recharts | Simple React charts for analytics, waste and prices |
| Object detection | YOLOv8 (Ultralytics) | Fast, runs on CPU, private (no internet) |
| Open-vocabulary detection | YOLO-World (`yolov8s-worldv2`) | Detects classes given as text, so vegetables outside the COCO list can be found |
| Zero-shot classifier | CLIP ViT-B/32 (open_clip) | Names each cropped box; better at naming than YOLO-World |
| Cloud vision (optional) | Google Gemini REST API via httpx | Very good coverage of groceries, but needs a billing-enabled key |
| Image handling | OpenCV, Pillow | Decode, resize, crop, draw boxes |
| OCR | Tesseract + pytesseract | Free, local, reads expiry dates from label photos |
| Scripts | PowerShell | The project is developed on Windows |
| Version control | Git + GitHub | Source history and submission |

## Models used
- **YOLOv8s (COCO)**: "Basic YOLO" mode. Knows only about 10 grocery-related classes (apple, banana, orange, broccoli, carrot, sandwich, donut, cake, pizza, hot dog).
- **YOLO-World v2 (small)**: "Local AI" mode. Detects the text classes listed in `backend/app/detection/world.py` (`CLASSES`, about 80 vegetables, fruits and packaged items).
- **CLIP ViT-B/32 (OpenAI weights via open_clip)**: second stage after YOLO-World. Each box is cropped and compared with text prompts. Matches below 0.30 are dropped.
- **Gemini** (`GEMINI_MODEL`, default `gemini-3.1-flash-lite`): optional cloud mode. The photo is sent to Google.
- **Tesseract 5**: OCR engine for expiry dates.
- Model weights are not stored in Git (`models/`, `backend/weights/`, `*.pt` are ignored). Use `scripts\download_model.ps1` and `scripts\download_world.ps1`.

## Difficulties we met and how they were solved
### Detection accuracy
1. **COCO YOLO knows only about 10 items.** It cannot see milk, rice, most vegetables or spices. This is a limit of the pretrained model, not a bug. Solution: added YOLO-World (text classes) and optional Gemini.
2. **Gemini stopped working.** First the default model returned 404 (model not found), so the default was changed. Later every `generateContent` call returned 403 `PERMISSION_DENIED`: "free tier is not available for this project". The key itself was valid (listing models worked). Billing must be enabled on the Google project. Temporary 503 errors are retried 3 times. The UI now shows the real reason.
3. **Gemini was the most accurate** in our test (it counted about 49 items on a fruit photo), but it needs billing and sends photos to Google. That is why a local mode was built.
4. **YOLO-World mislabelled items.** Pears became "Bottle Gourd" and some fruit became "Apricot" or "Bell Pepper". Adding more classes (40 to 80) made similar classes confuse each other. Solution: a second stage with CLIP that names each cropped box, plus class-agnostic duplicate removal, tiling for large photos and box-size filters. Status: implemented, but accuracy is not yet measured on a labelled test set.
5. **Hidden or stacked items are missed** (for example bananas behind other fruit). This is a box detection limit.
6. **Test photos were weak.** The sample images were 474 px thumbnails and one was a cartoon, so they are not a fair test. A proper test needs real photos of 1000 px or more.
7. **Merging YOLO and Gemini.** When both saw the same object with different names, YOLO won and the better Gemini name was lost. Fixed: Gemini's name wins when names differ.

### OCR for expiry dates
- The date parser first treated `MFG` dates as expiry when `MFG` and `EXP` were on one line. A test caught it. Fixed by choosing the keyword closest to the date.
- OCR can misread curved, embossed or dot-matrix prints, so the user must confirm the date before saving.

### Environment and tooling (Windows)
- PowerShell treated warnings written to stderr (Python, npm notices) as errors. Scripts now use `Continue` and filter that noise.
- A backtick inside a double-quoted PowerShell string broke a script. Single-quoted strings are used for such text.
- `npm run build` while the dev server runs breaks the shared `.next` folder (`Cannot find module for page`). Stop the dev server or delete `frontend/.next` before building.
- On Windows `uvicorn --reload` can leave a zombie process holding port 8002, so the new backend never started and new routes returned 404. Fix: stop all `python.exe` with `taskkill /T`, then start again. `scripts\start_all.ps1` handles the ports.
- `main.py` registered routers inside a `for` loop, so a simple patch failed. New routers are included after the loop.
- A corrupted line in `backend/.env` caused a python-dotenv parse warning. It was removed.
- Paths with brackets, such as `OIP (11).webp`, need `-LiteralPath` in PowerShell.

### Git and GitHub
- `frontend/` had its own nested `.git`, so only one entry was staged. Fixed by moving that folder out (`backups/frontend_git_old`).
- CLIP weights (338 MB) exceed GitHub's 100 MB limit. `.gitignore` now excludes weights, `.env*`, databases and backups.
- Secrets: the `GEMINI_API_KEY` is only in `backend/.env`, never in Git. `.env.example` has names only.

### Data
- All seeded data is DEMO (`is_demo=True`). CSV import adds real data. "Clear demo data" removes only DEMO rows and keeps demo products still used by real records. Reset demo data in Settings adds demo data again.

## Honest limits
- Detection names and counts are AI estimates. Always review a scan before saving to inventory.
- Local AI is zero-shot and not trained on a grocery dataset. Accuracy has not been measured on a labelled test set yet.
- Nutrition values and prices are approximate. Expiry dates are only as good as the OCR or manual entry.
- No login or user accounts yet. Do not expose the app to the internet as it is.

## Setup on a new PC
1. Install Python 3.11, Node.js, Git and Tesseract (`winget install -e --id UB-Mannheim.TesseractOCR`).
2. `git clone https://github.com/Zubair-eng-web/Grocery_detection_item.git`
3. `scripts\setup.ps1`, then copy `backend\.env.example` to `backend\.env` (add `GEMINI_API_KEY` only if billing is enabled).
4. `scripts\download_model.ps1` and `scripts\download_world.ps1` (large first-time download).
5. `scripts\start_all.ps1`, then open http://localhost:3002

## Future work
- Measure accuracy on 20-30 labelled real photos and report the percentage.
- Train a custom YOLO on a grocery dataset (for example Fruits-360 or a Roboflow grocery set).
- Login and user accounts, then Docker deployment.