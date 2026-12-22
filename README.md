# OrderAI — Smart B2B Order Intake Assistant

**Tagline:** *Capture. Validate. Confirm.*

OrderAI is a full-stack AI-powered B2B order intake and validation platform built for an industrial fasteners distributor. It automates reading multilingual WhatsApp messages, handwritten order photos, and PDF purchase orders—combining **Gemini AI** for structured extraction with **deterministic catalog validation** against master SQLite records.

---

## 1. Problem Statement

An industrial fasteners distributor receives 60+ daily customer orders via informal WhatsApp messages (English, Hindi, Telugu, and mixed-language shorthand), handwritten notes, and PDFs. Manual order entry is slow and causes wrong SKU selection, invalid units, missed delivery dates, and billing disputes.

OrderAI solves this end-to-end:
- **Never guesses** missing dimensions, lengths, sizes, or customer accounts.
- **Validates deterministically** against the **84 master SKUs** and **12 master customers** imported from `Hackathon_Master_Data.xlsx` (`T1 Data`).
- **Requests concise clarifications** in the customer's preferred language.
- **Supports follow-up edits** on existing draft orders with full conversation timeline and before/after change history.
- **Protects confirmed orders** from accidental modification or deletion and exports clean CSV/Excel sheets.

---

## 2. Key Features & 5-Step Workflow

1. **Input Received**: Paste multilingual WhatsApp text or upload JPG/JPEG/PNG/PDF documents (`pypdf` + Gemini multimodal OCR).
2. **AI Processing**: Gemini (`gemini-3.5-flash-lite`) extracts customer name/ID, delivery date (resolved against reference date `2026-12-22`), delivery notes, and line items as strict JSON.
3. **Catalog Validation**: Strict matching priority — `(1)` Exact SKU → `(2)` Exact `item_name` → `(3)` Category/nickname with required size/length/material → `(4–5)` Fuzzy suggestions only. Unit validation against `valid_units`.
4. **Review & Edit**: Interactive line-item editor, smart clarification replies (`/clarify`), multilingual follow-up messages (`/follow-up`), conversation timeline, and before/after change history.
5. **Confirm Order**: Manual confirmation only after all customer, delivery date, SKU, quantity, and unit checks pass. Confirmed orders are locked and exportable to CSV/Excel.

---

## 3. Tech Stack & Architecture

- **Frontend**: React 18, Vite, Tailwind CSS, React Router, Lucide React, Recharts, Axios
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, `openpyxl`, `pypdf`, `Pillow`, `google-genai`
- **Database**: SQLite (`backend/orderai.db`) with foreign-key and `CHECK` constraints
- **AI**: Google Gemini API (`gemini-3.5-flash-lite`), called securely from the backend only

---

## 4. Project Folder Structure

```text
B2B/
├── .env.example
├── .gitignore
├── README.md
├── data/
│   ├── Hackathon_Master_Data.xlsx
│   └── OrderAI_Dashboard_Reference.jpg
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/config.py
│   │   ├── database/session.py
│   │   ├── models/models.py
│   │   ├── schemas/schemas.py
│   │   ├── api/routes.py
│   │   └── services/
│   │       ├── catalog_validator.py
│   │       ├── document_service.py
│   │       ├── gemini_service.py
│   │       └── order_update_service.py
│   ├── scripts/
│   │   ├── import_data.py
│   │   └── reset_orders.py
│   └── tests/
│       ├── test_validation_regression.py
│       ├── test_phase6_clarify_followup.py
│       ├── test_phase7_confirm_export.py
│       └── test_phase8_edge_cases.py
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── services/api.js
        ├── components/
        │   ├── Layout.jsx
        │   ├── KpiCard.jsx
        │   ├── WorkflowStepper.jsx
        │   └── StatusBadge.jsx
        └── pages/
            ├── Dashboard.jsx
            ├── NewOrder.jsx
            ├── Orders.jsx
            ├── OrderDetail.jsx
            ├── ProductCatalog.jsx
            ├── Customers.jsx
            └── Settings.jsx
```

---

## 5. Windows Installation & Setup

### Prerequisites
- Python 3.11+ (tested with Python 3.13.5)
- Node.js 20+ and npm

### 1) Environment Variables
Copy `.env.example` to `.env` (never commit `.env`):
```powershell
Copy-Item .env.example .env
```
Set your Gemini API key in `.env` (or system environment variable `GEMINI_API_KEY`):
```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./backend/orderai.db
REFERENCE_DATE=2026-12-22
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAX_UPLOAD_SIZE_MB=10
VITE_API_BASE_URL=http://localhost:8001/api
```

### 2) Install Backend & Frontend Dependencies
```powershell
pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
```

### 3) Import Master Data (Idempotent)
Imports **84 products** and **12 customers** from `data/Hackathon_Master_Data.xlsx` (`T1 Data`) without creating duplicates:
```powershell
python backend\scripts\import_data.py
```
*(Optional)* To clear only test/demo orders while preserving all 84 products and 12 customers:
```powershell
python backend\scripts\reset_orders.py
```

---

## 6. Running the Application

**Terminal 1 — FastAPI Backend (Port `8001`):**
```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --reload
```

**Terminal 2 — Vite React Frontend (Port `5173`):**
```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```
Open `http://127.0.0.1:5173/` in your browser.

---

## 7. API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Database & master record counts |
| `GET` | `/api/settings` | Public backend & reference date config |
| `GET` | `/api/dashboard/stats` | Live KPI counts, analytics distribution, recent orders |
| `GET` | `/api/products` | Search & filter 84 catalog SKUs |
| `GET` | `/api/customers` | Search & filter 12 master customers |
| `POST` | `/api/orders/upload` | Upload JPG/JPEG/PNG/PDF + OCR/text extraction |
| `POST` | `/api/orders/extract` | Gemini structured extraction + catalog validation + draft save |
| `POST` | `/api/orders/validate` | Deterministic validation for edited items |
| `GET` | `/api/orders` | List orders with status/search filters |
| `GET` | `/api/orders/{order_id}` | Full order detail, items, and messages |
| `PUT` | `/api/orders/{order_id}` | Update draft order items/customer/date |
| `POST` | `/api/orders/{order_id}/clarify` | Process customer clarification reply |
| `POST` | `/api/orders/{order_id}/follow-up` | Process multilingual follow-up instruction |
| `GET` | `/api/orders/{order_id}/messages` | Conversation timeline |
| `GET` | `/api/orders/{order_id}/changes` | Before/after change history |
| `POST` | `/api/orders/{order_id}/confirm` | Re-validate & manually confirm order |
| `DELETE` | `/api/orders/{order_id}` | Safely delete non-confirmed draft order |
| `GET` | `/api/orders/export` | Export orders as `csv` or `xlsx` |

---

## 8. Running Tests & Production Build

```powershell
# Run all Phase 1-8 backend tests
python -m pytest backend\tests -v

# Build frontend for production
cd frontend
npm run build
```

---

## 9. 3–5 Minute Hackathon Demo Walkthrough

1. **Dashboard Overview (`/`)**:
   - Point out live SQLite KPI cards, 5-step Workflow Stepper, and Recharts `Order Analytics` donut chart.
   - Briefly show **Product Catalog** (`84` fastener SKUs from `T1 Data`) and **Customers** (`12` accounts with preferred languages).
2. **Incomplete Multilingual Input (`/new-order`)**:
   - Paste: `bhai 50 nos hex bolt M10, 20 washer, kal tak bhej dena`
   - Click **Process Order** → show that OrderAI **does not guess** bolt length or washer size (`Needs Review`), resolves `kal` → `2026-12-23`, and asks one combined Hindi clarification question.
3. **Clarification & Telugu-English Follow-up (`/orders/:id`)**:
   - In **Clarification Management**, enter: `Sri Balaji Engineering Works. Hex Bolt M10 x 40 mm MS 4.6 and 20 nos Plain Washer M10 MS.` → click **Apply Reply**.
   - Show matched customer `C001 — Sri Balaji Engineering Works`, `HB-MS-M10-40` (`Valid`), and `PW-MS-M10` (`Valid`).
   - In **Follow-up Message**, enter: `Quantity 50 nunchi 100 cheyyi, delivery Friday.` → click **Send Follow-up**.
   - Show **Order Change History** (`50 -> 100`, `2026-12-23 -> 2026-12-25`) and **Conversation Timeline**.
4. **PDF / Image Upload (`/new-order` → Method B)**:
   - Upload a handwritten order image or PDF for `C002 — Gupta Hardware Stores` (`HB-MS-M8-30`, `HN-MS-M8`), showing OCR/PDF extraction and exact SKU matching.
5. **Manual Confirmation & Export (`/orders/:id` & `/orders`)**:
   - Click **Confirm Order** → transitions to `Confirmed` (`Step 5 of 5`), locks editing/deletion, and updates Dashboard analytics.
   - On **Orders**, click **Export CSV** / **Export Excel** to download the confirmed order sheet.

---

## 10. Verified Screenshots

- **Dashboard & Live Analytics**: `browser_evidence/.../final_step_41.png`
- **Clarification & Follow-up Timeline**: `browser_evidence/.../final_step_14.png`
- **Orders List, Export & Draft Deletion**: `browser_sandbox/screenshots/step_38_shot_1.png`
