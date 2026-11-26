# Agentic AI Restaurant Platform

FastAPI + MongoDB + React. Customers order from a menu or by chatting with an AI waiter that uses tools and RAG. Staff run the kitchen from an admin dashboard.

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
cp backend/.env.example backend/.env   # set JWT_SECRET, ADMIN_*, GEMINI_API_KEY
docker compose up --build              # http://localhost:8080 · API docs at /api/docs
```
Migrations and seeding (roles, sample menu, coupons, restaurant info, admin) run automatically and idempotently on startup.

## Tests
```bash
cd backend && pytest        # separate <DB_NAME>_pytest_* database + scripted mock LLM
```

## Key endpoints
Interactive docs: `/api/docs`. Routes: `auth/register|login|me`, `menu`, `menu/categories`, `menu/search`, `menu/{id}`, `cart`, `cart/items`, `cart/coupon`, `orders`, `orders/{id}/cancel`, `chat/message` (SSE), `chat/sessions`, `admin/stats|orders|menu|categories|reports/sales|tool-logs|audit-logs|rag/reindex`, `restaurant`, `health`.
