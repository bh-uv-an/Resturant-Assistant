# PRD: Agentic AI Restaurant Management & Ordering Platform

## Original problem statement
Build a production-ready Agentic AI-powered Restaurant Management and Food Ordering Application (Python backend, React frontend). Customers talk to an AI restaurant assistant in natural language. The agent picks tools, retrieves menu knowledge with RAG, manages carts, places orders (with explicit confirmation and idempotency) and retrieves order info. Gemini is the first LLM, behind a provider-independent abstraction (Gemini, OpenAI, Anthropic, Ollama) with tool calling and streaming. Pluggable embeddings and vector store. Required: menu tools, RAG tools (never invent ingredients or allergens; prices and availability come from the DB), order tools (create/add/remove/update/cart/total/confirm/details/status/history/all/cancel), customer, restaurant and admin tools, a normalized schema, repositories and services, JWT + RBAC, rate limiting, prompt-injection defenses, audit and tool logs, health checks, tests, Docker, README and API docs, sample menu data. UIs: customer (home, menu, filters, dish details, cart, checkout, history, tracking), AI chat (streaming, tool indicators, rich dish cards and actions), admin (overview, orders, menu, categories, availability, sales reports, tool logs).

User choices: build a working end-to-end app now; use the user's own Gemini API key; INR with 5% GST; restaurant name to be supplied later (placeholder). Extra request: it must not break under concurrent users or heavy load.

Platform deviations (explained to the user): MongoDB instead of MySQL (versioned migrations instead of Alembic); CRA React JS instead of Vite + TypeScript.

## Architecture
- Backend `/app/backend/app`: core (config, security, logging, errors, rate_limit, deps), database (connection, migrations, seed_data), models/documents.py, repositories/*, services/*, api/v1/*, agents (orchestrator, tool_registry, prompts, ui, 34 tools), llm (base, gemini, openai, anthropic, ollama, factory), rag (embeddings, vector_store, ingestion, retriever, pipeline).
- Frontend `/app/frontend/src`: context (Auth, Shell), hooks (useCart, useChat with SSE), components (menu, cart, chat, layout), pages (Home, Auth, Orders, admin/*).
- Concurrency: stateless JWT API; Mongo-backed rate limits, session locks and RAG index version; atomic cart ops; unique idempotency index; atomic order counter; compare-and-set status transitions; transactions when a replica set is present.

## User personas
- Diner: browses and orders on the web or by chat.
- Kitchen staff (role staff): manage orders and availability.
- Owner/admin: full menu, category, report and log access.

## Implemented (2026-11-16)
- Auth (register, login, me, profile), bcrypt, brute-force lockout, RBAC (customer, staff, admin), seeded admin.
- Menu (17 sample dishes, 6 categories), filters, search, details with verified allergens and nutrition.
- Cart and server pricing (coupons WELCOME10 and FEAST50, 5% GST, ₹40 delivery under ₹499), checkout, idempotent orders, tracking, cancellation.
- AI chat over SSE with Gemini (gemini-2.5-flash, v1beta), 34 tools, two-step confirmation (server-enforced plus a cart-hash check), rich UI blocks, session history.
- RAG: Gemini embeddings (gemini-embedding-001, 768d) with a local fallback, incremental ingestion, hybrid retrieval, reindex after menu edits.
- Admin: KPIs, orders and status changes, menu CRUD and availability, categories, sales reports (charts), tool logs, audit logs, manual RAG reindex.
- 16 pytest tests (separate test DB, mock LLM), Dockerfiles, docker-compose, README, .env.example.

## Known limitations
- The Gemini key is on Google's FREE TIER (20 requests/day for gemini-2.5-flash). The chat shows a friendly "usage limit" message once that is used up. Enabling billing removes the limit.
- The chat order-confirmation flow could not be re-verified end-to-end after the quota ran out. It is covered by unit tests and a server-side token check.
- CORS_ORIGINS is "*" (Bearer auth, no cookies). Restrict it to the production domain at deploy time.

## Backlog
- P1: Real-time order push (SSE/WebSocket) instead of polling; online payments (Stripe or Razorpay); reorder button.
- P2: Staff user management UI; Chroma or Atlas Vector Search adapter; frontend Vitest suite; voice input in chat.

## Next tasks
- Replace the restaurant name, address and phone placeholders (`RESTAURANT_NAME` env, `restaurant_settings`, `RESTAURANT_NAME` constant in SiteHeader.jsx).
- Upgrade the Gemini key quota, then re-run the chat confirmation test.
