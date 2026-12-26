# Agentic AI Restaurant Platform

FastAPI + MongoDB + React. Customers order from a menu or by chatting with an AI waiter that uses tools and RAG. Staff run the kitchen from an admin dashboard.

Customers can also scan a table QR code to open a guest AI waiter session and place an individual dine-in order. Admins create and print table QR codes from **Admin → Tables & QR codes**. Dine-in orders support payment at the table or each hotel's own Razorpay Checkout credentials.

Hotel admins can upload a separate UPI QR image from **Admin → Payment QR**. It is stored with that hotel's database, offered for dine-in checkout, and downloadable for printing at the property; it does not replace table-order QR codes. Static UPI QR transfers are not verified automatically: the order remains pending until staff verifies the transfer and confirms payment from the order list.

### Multi-hotel SaaS
Requests are routed by `X-Restaurant-Slug` into a separate MongoDB database for each hotel. Storefronts use `/r/<slug>` URLs; the original `DB_NAME` remains the default hotel's database. Configure `DEFAULT_TENANT_SLUG` (also pass it as the frontend build arg `REACT_APP_DEFAULT_TENANT_SLUG`), `PLATFORM_ADMIN_EMAIL`, a strong `PLATFORM_ADMIN_PASSWORD` (at least 16 characters), and a persistent Fernet `TENANT_SECRETS_KEY` in `backend/.env`. The platform-admin account is created in the platform database on first startup only; its password is stored as a hash. Generate the payment-secret encryption key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.

Sign in to the platform console at `/platform/login`. It can provision hotels, suspend/reactivate them, reset a hotel's primary admin credentials, view basic usage, set plan/subscription metadata, and inspect tenant orders or customer profiles. Cross-tenant order/customer reads are logged in platform activity. Subscription status is manual metadata only; recurring billing is not integrated. Tenant admin accounts continue to sign in at `/r/<slug>/login` and only manage their own hotel's operations. Platform provisioning is no longer authorized by a shared API key.

Hotel admins can update their name and pricing at `PUT /api/v1/admin/tenant/settings`, configure encrypted Razorpay credentials at `PUT /api/v1/admin/tenant/payment-settings`, or manage the UPI QR image at `/api/v1/admin/tenant/upi-qr`; configure each gateway webhook at `/api/v1/tenants/<slug>/payments/razorpay/webhook`. New tenant provisioning still initializes the existing sample menu and coupons, so review that onboarding behavior before production use.

> **Database note:** this workspace runs on **MongoDB**, not MySQL. The schema is still modelled as normalized collections, with unique indexes, referential checks in the service layer, soft deletes, versioned migrations (`app/database/migrations.py`, which plays the role of Alembic) and multi-document transactions when a replica set is available (docker-compose runs one).

For startup instructions, PowerShell examples, authentication, and a complete endpoint checklist, see the [Backend API Testing Guide](./backend/API_TESTING_README.md).

## Architecture
```
React (CRA, Tailwind, shadcn, TanStack Query)
   │  REST /api/v1 + SSE /api/v1/chat/message
FastAPI ── api/v1 (routers, auth, RBAC, rate limits)
   ├── services/       business rules (pricing, cart, orders, reports)
   ├── repositories/   all DB access (atomic updates, CAS status changes)
   ├── agents/         LangGraph orchestrator · LangChain tools · prompts · tools/*
   ├── llm/            LangChain chat models → Gemini | OpenAI | Anthropic | Ollama (factory)
   └── rag/            ingestion → embeddings (Gemini|OpenAI|local) → vector store (Mongo, pluggable) → hybrid retriever
MongoDB
```
* **Agent orchestration**: LangGraph manages the streamed model/tool loop; LangChain chat integrations support Gemini, OpenAI, Anthropic and Ollama. Switch with `LLM_PROVIDER=gemini|openai|anthropic|ollama`, plus that provider's key or URL. Existing chat SSE events and role-filtered, validated tool execution remain compatible.
* **Money is never touched by the LLM**: `services/pricing.py` computes subtotal, coupon, 5% GST, delivery and total in paise. Order lines snapshot the name, description, category and unit price at the time of ordering.
* **Order safety**: two-step confirmation (the summary is shown in one turn and placing the order needs a later turn plus an unchanged cart hash), idempotency keys enforced by a unique index on `(user_id, idempotency_key)`, an atomic order counter, and compare-and-set status transitions.
* **Concurrency**: the API is stateless (JWT). Rate limits, chat-session locks and the RAG index version all live in MongoDB, so any number of workers or replicas behave the same. bcrypt runs in a threadpool.
* **RAG**: dish documents are chunked into overview, ingredients/allergens and preparation/nutrition sections. Re-embedding is incremental by content hash. Retrieval blends cosine similarity, keyword overlap and a dish-name boost. Prices and availability always come from live DB rows.
* **Security**: RBAC (customer, staff, admin) at both route and tool level, Pydantic-validated tool arguments, regex-escaped search, prompt-injection rules, redacted tool logs, audit log, security headers and request IDs.

## ER diagram
```mermaid
erDiagram
  roles ||--o{ users : "role name"
  users ||--o| carts : owns
  users ||--o{ orders : places
  users ||--o{ chat_sessions : has
  categories ||--o{ menu_items : contains
  menu_items ||--o{ order_items : "snapshot in orders.items[]"
  orders ||--|| payments : "1:1"
  coupons ||--o{ orders : "applied code"
  chat_sessions ||--o{ chat_messages : contains
  chat_sessions ||--o{ tool_execution_logs : produces
  users ||--o{ audit_logs : acts
```
`menu_item_ingredients` and `order_items` are embedded arrays, the document-model equivalent of those join tables.

## Run locally
```bash
cp backend/.env.example backend/.env   # set JWT_SECRET, PLATFORM_ADMIN_*, TENANT_SECRETS_KEY
docker compose up --build              # http://localhost:8080 · API docs at /api/docs
```
Migrations and seeding (roles, sample menu, coupons, restaurant info, admin) run automatically and idempotently on startup.

## Tests
```bash
cd backend && pytest        # separate <DB_NAME>_pytest_* database + scripted mock LLM
```

## Key endpoints
Interactive docs: `/api/docs`. Tenant routes use `X-Restaurant-Slug`; the browser storefront is `/r/<slug>`. Platform-admin routes include `platform/auth/login|me`, `platform/tenants`, `platform/tenants/{slug}`, `platform/tenants/{slug}/admin-account`, `platform/tenants/{slug}/orders|customers`, and `platform/activity`. Hotel routes include `tenants/{slug}`, `auth/register|login|me`, `dine-in/session`, `menu`, `menu/categories`, `menu/search`, `menu/{id}`, `cart`, `cart/items`, `cart/coupon`, `orders`, `orders/{id}/cancel|razorpay|switch-to-cash-at-table`, `payments/razorpay/verify`, `tenants/{slug}/payments/razorpay/webhook`, `admin/tenant/settings|payment-settings|upi-qr`, `admin/orders/{id}/payment-received`, `chat/message` (SSE), `chat/sessions`, `admin/stats|orders|menu|categories|tables|reports/sales|tool-logs|audit-logs|rag/reindex`, `restaurant` (including public `restaurant/upi-qr`), `health`.
