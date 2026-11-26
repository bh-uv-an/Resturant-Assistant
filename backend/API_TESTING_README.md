# Backend API Testing Guide

This is a manual reference for starting the app, authenticating, exercising the customer and admin flows, and finding every HTTP endpoint.

## Current status

The backend includes the RAG pipeline, audit/tool-log functions, cart repository operations, and registered agent tools. Use the checks below to verify your running environment; provider-backed chat still requires a valid provider configuration.

## 1. Start the application

### Docker Compose (recommended)

The Compose file expects a local `backend/.env` file. In PowerShell, copy the example and generate a strong JWT secret:

```powershell
Copy-Item .\backend\.env.example .\backend\.env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the generated value into `JWT_SECRET`. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` if you want startup to create an admin account, and configure the API key for the `LLM_PROVIDER` you choose if you want AI chat. Compose supplies the MongoDB service URL. Keep `backend/.env` private and do not commit it.

From the project root in PowerShell:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

For the backend-only automated tests, open another terminal:

```powershell
Set-Location .\backend
python -m pytest -q
```

These are focused code tests; use the manual API checklist below to exercise the running MongoDB-backed application.

The frontend container proxies `/api/` to the backend, so use:

```powershell
$base = "http://localhost:8080"
```

### Run the backend directly

Start MongoDB separately, make sure `backend/.env` contains the required settings, then run:

```powershell
Set-Location .\backend
python -m uvicorn server:app --reload --port 8001
$base = "http://localhost:8001"
```

## 2. Open interactive API docs

With the service running, browse to:

- Swagger UI: `$base/api/docs`
- ReDoc: `$base/api/redoc`
- OpenAPI JSON: `$base/api/openapi.json`

Swagger is the quickest way to try an endpoint: open a route, select **Try it out**, enter its parameters/body, then select **Execute**. For protected routes, use **Authorize** and enter the token value returned by login.

Check service health first:

```powershell
Invoke-RestMethod "$base/api/health"
```

## 3. Register, sign in, and prepare a bearer token

Registration creates a customer account. Use a unique email address for each test run.

```powershell
$registerBody = @{
    email = "customer@example.com"
    password = "ChangeThisPassword123!"
    name = "API Test Customer"
    phone = "9876543210"
} | ConvertTo-Json

$registered = Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/auth/register" `
    -ContentType "application/json" `
    -Body $registerBody

$token = $registered.access_token
$headers = @{ Authorization = "Bearer $token" }
```

Alternatively, log in with an existing user:

```powershell
$loginBody = @{
    email = "customer@example.com"
    password = "ChangeThisPassword123!"
} | ConvertTo-Json

$login = Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/auth/login" `
    -ContentType "application/json" `
    -Body $loginBody

$token = $login.access_token
$headers = @{ Authorization = "Bearer $token" }
```

Send `$headers` on authenticated requests. Swagger's **Authorize** dialog can also set the bearer token for you.

## 4. Recommended customer test flow

Use a dedicated test account and avoid placing real orders.

### Browse the menu

```powershell
$menu = Invoke-RestMethod "$base/api/v1/menu"
$menu | Select-Object -First 5

Invoke-RestMethod "$base/api/v1/menu/categories"
Invoke-RestMethod "$base/api/v1/menu/search?q=biryani"
```

Choose an available menu item from `$menu`, then use its `id`:

```powershell
$item = $menu | Where-Object { $_.is_available } | Select-Object -First 1
$item.id
```

### Add to cart and review totals

```powershell
$addBody = @{
    menu_item_id = $item.id
    quantity = 1
    notes = ""
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/cart/items" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $addBody

Invoke-RestMethod "$base/api/v1/cart" -Headers $headers
```

### Place and inspect an order

`idempotency_key` must be at least 8 characters. Use a fresh key for a new test order; retrying with the same key is intentionally idempotent.

```powershell
$orderBody = @{
    idempotency_key = [guid]::NewGuid().ToString()
    delivery_address = "1 Test Street"
    phone = "9876543210"
    notes = "API test"
    source = "web"
} | ConvertTo-Json

$order = Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/orders" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $orderBody

$order
Invoke-RestMethod "$base/api/v1/orders" -Headers $headers
Invoke-RestMethod "$base/api/v1/orders/$($order.order_number)" -Headers $headers
```

Cancellation is allowed only while an order is `PENDING` or `CONFIRMED`:

```powershell
$cancelBody = @{ reason = "API test cleanup" } | ConvertTo-Json
Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/orders/$($order.order_number)/cancel" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $cancelBody
```

### Test chat streaming

Chat replies are Server-Sent Events (SSE), not a single JSON response. Use `curl.exe` (not PowerShell's `curl` alias) with `-N` to display events as they arrive:

```powershell
curl.exe -N -X POST "$base/api/v1/chat/message" `
    -H "Authorization: Bearer $token" `
    -H "Content-Type: application/json" `
    -d '{"message":"Show me vegetarian dishes"}'
```

The stream can contain `session`, `token`, `tool_start`, `tool_end`, `ui`, `error`, and `done` events. Copy a returned `session_id` to continue or inspect the conversation:

```powershell
Invoke-RestMethod "$base/api/v1/chat/sessions" -Headers $headers
Invoke-RestMethod "$base/api/v1/chat/sessions/<session_id>" -Headers $headers
```

If chat reports that the assistant is not configured, check `LLM_PROVIDER` and the matching provider key/URL in the backend environment.

## 5. Admin testing

Registration always creates a customer. Use the account seeded from `ADMIN_EMAIL` and `ADMIN_PASSWORD` to test admin-only routes:

```powershell
$adminLoginBody = @{
    email = "<ADMIN_EMAIL>"
    password = "<ADMIN_PASSWORD>"
} | ConvertTo-Json

$adminLogin = Invoke-RestMethod -Method Post `
    -Uri "$base/api/v1/auth/login" `
    -ContentType "application/json" `
    -Body $adminLoginBody

$adminHeaders = @{ Authorization = "Bearer $($adminLogin.access_token)" }
Invoke-RestMethod "$base/api/v1/admin/stats" -Headers $adminHeaders
Invoke-RestMethod "$base/api/v1/admin/orders" -Headers $adminHeaders
```

Admin mutation bodies are available in Swagger. Common examples:

```powershell
$statusBody = @{ status = "CONFIRMED"; note = "API test" } | ConvertTo-Json
Invoke-RestMethod -Method Patch `
    -Uri "$base/api/v1/admin/orders/<order_number>/status" `
    -Headers $adminHeaders -ContentType "application/json" -Body $statusBody

$availabilityBody = @{ is_available = $true } | ConvertTo-Json
Invoke-RestMethod -Method Patch `
    -Uri "$base/api/v1/admin/menu/<item_id>/availability" `
    -Headers $adminHeaders -ContentType "application/json" -Body $availabilityBody
```

Staff accounts can use order-management, availability, and reporting routes, but cannot use admin-only menu-management or log routes.

## 6. Endpoint reference

All versioned routes begin with `/api/v1`. “Customer” means a signed-in customer or admin where the route uses the `orders:own`/`cart:write` permission; public routes require no token.

### Health and authentication

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Health, database, LLM and RAG status |
| POST | `/api/v1/auth/register` | Public | Register a customer |
| POST | `/api/v1/auth/login` | Public | Sign in and receive a bearer token |
| GET | `/api/v1/auth/me` | Signed in | Read own profile |
| PATCH | `/api/v1/auth/me` | Signed in | Update own name, phone, or address |

### Restaurant and menu

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/restaurant` | Public | Restaurant details, hours, and open status |
| GET | `/api/v1/restaurant/offers` | Public | Active offers |
| GET | `/api/v1/restaurant/delivery` | Public | Delivery details |
| GET | `/api/v1/menu` | Public | List menu; optional `category`, `search`, `dietary`, `min_price`, `max_price`, `available_only` |
| GET | `/api/v1/menu/categories` | Public | Active categories |
| GET | `/api/v1/menu/search?q=<text>` | Public | Search menu |
| GET | `/api/v1/menu/{item_id}` | Public | Dish details |

### Cart and orders

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/cart` | Customer/admin | Read own cart and calculated totals |
| POST | `/api/v1/cart/items` | Customer/admin | Add `{menu_item_id, quantity, notes}` |
| PATCH | `/api/v1/cart/items/{item_id}` | Customer/admin | Set `{quantity}`; zero removes |
| DELETE | `/api/v1/cart/items/{item_id}` | Customer/admin | Remove an item |
| DELETE | `/api/v1/cart` | Customer/admin | Empty own cart |
| POST | `/api/v1/cart/coupon` | Customer/admin | Apply `{code}`; use `null` to remove |
| POST | `/api/v1/orders` | Customer/admin | Place an order from own cart |
| GET | `/api/v1/orders?limit=20&skip=0` | Customer/admin | List own orders |
| GET | `/api/v1/orders/{order_id}` | Customer/admin | Read own order; the frontend uses its order number |
| POST | `/api/v1/orders/{order_id}/cancel` | Customer/admin | Cancel while pending or confirmed |

### Chat

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/api/v1/chat/message` | Signed in | Send `{message, session_id?}`; returns SSE |
| GET | `/api/v1/chat/sessions` | Signed in | List own sessions |
| GET | `/api/v1/chat/sessions/{session_id}` | Signed in | Read a session and its messages |
| DELETE | `/api/v1/chat/sessions/{session_id}` | Signed in | Soft-delete own session |

### Admin

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/admin/stats` | Staff/admin | Dashboard KPIs |
| GET | `/api/v1/admin/orders` | Staff/admin | Filter/list all orders |
| PATCH | `/api/v1/admin/orders/{order_id}/status` | Staff/admin | Advance order status |
| GET | `/api/v1/admin/menu` | Staff/admin | List menu including unavailable items |
| POST | `/api/v1/admin/menu` | Admin | Create a dish |
| PATCH | `/api/v1/admin/menu/{item_id}` | Admin | Update a dish |
| PATCH | `/api/v1/admin/menu/{item_id}/availability` | Staff/admin | Toggle availability |
| DELETE | `/api/v1/admin/menu/{item_id}` | Admin | Soft-delete a dish |
| GET | `/api/v1/admin/categories` | Staff/admin | List all categories |
| POST | `/api/v1/admin/categories` | Admin | Create a category |
| PATCH | `/api/v1/admin/categories/{cat_id}` | Admin | Update a category |
| DELETE | `/api/v1/admin/categories/{cat_id}` | Admin | Soft-delete an empty category |
| GET | `/api/v1/admin/reports/sales?days=7` | Staff/admin | Sales report |
| GET | `/api/v1/admin/tool-logs` | Admin | Tool execution logs |
| GET | `/api/v1/admin/audit-logs` | Admin | Audit trail |
| POST | `/api/v1/admin/rag/reindex` | Admin | Rebuild the RAG index |

## 7. Common responses and troubleshooting

- `401`: missing, expired, or invalid bearer token; log in again.
- `403`: the signed-in role does not have permission for that route.
- `404`: the requested item/order/session does not exist or is not accessible to this user.
- `409`: a conflict such as a duplicate account, locked chat session, or stale order confirmation.
- `422`: request body or query parameters failed validation; compare with the Swagger schema.
- `429`: rate limit reached; wait before retrying.
- `500`: inspect `docker compose logs -f backend` (or the Uvicorn terminal).

For chat SSE, use `curl.exe -N`; ordinary JSON clients may wait for the full stream before displaying it. For orders, use a test account and a fresh idempotency key, and cancel the test order if its status permits.

## 8. Backend verification checklist

Run these checks in order using a disposable test account and test data. Unless stated otherwise, a successful API response is JSON. For negative cases, verify both the HTTP status and that the response contains a useful `detail`; do not treat a server error (`500`) as an expected validation failure.

### A. Startup and service checks

| Check | How to test | Expected result |
|---|---|---|
| MongoDB and containers | `docker compose ps` | `mongo` is healthy; `backend` and `frontend` are running. |
| Backend health | `Invoke-RestMethod "$base/api/health"` | `status` is `ok`, `database` is `true`; provider and RAG fields are present. |
| OpenAPI is served | Open `$base/api/openapi.json` or `$base/api/docs` | HTTP 200; the API paths are listed. |
| Proxy to backend | `Invoke-RestMethod "$base/api/v1/menu"` using `$base = "http://localhost:8080"` | Returns a menu list, not a proxy error. |
| Startup seed | Review menu/categories and login with the seeded admin, if configured | Sample menu/categories exist. Admin creation only happens if that email is not already in the database. |

If a check fails, inspect `docker compose logs --tail=150 backend mongo frontend` before testing further.

### B. Authentication and permissions

| Check | Request | Expected result |
|---|---|---|
| Register valid customer | `POST /auth/register` with valid, unique email, password (8–128 chars), name and optional phone | HTTP 201; user and bearer token returned; user role is `customer`. |
| Duplicate registration | Repeat registration with the same email | HTTP 409; no second account is created. |
| Invalid registration | Try invalid email, missing name, password under 8 characters, or overlong values | HTTP 422; no account is created. |
| Valid login | `POST /auth/login` with correct credentials | HTTP 200; token can call `/auth/me`. |
| Invalid login | Wrong password or unknown email | HTTP 401; response does not disclose whether the email exists. |
| Failed-login lockout | On a dedicated test email, make five bad-password attempts from the same IP, then try again | The next attempt is rate-limited/locked (HTTP 429); do not use your real admin account for this test. |
| Missing/invalid token | Call `/auth/me` with no token or a malformed token | HTTP 401. |
| Update own profile | `PATCH /auth/me` with name, phone or `default_address` | HTTP 200; `/auth/me` shows the updated fields and does not expose `password_hash`. |
| Customer denied staff route | Customer token calls `/admin/orders` | HTTP 403. |
| Staff role boundaries | Provision a staff account in a disposable DB, then try `/admin/orders`, `/admin/menu`, `/admin/categories`, and `/admin/audit-logs` | Staff can manage/view orders, availability and reports; menu/category management and log routes are denied. Registration itself always creates a customer. |

`/auth/register` and `/auth/login` also share the configured auth request rate limit. Avoid repeatedly retrying during the rest of the test run.

### C. Public restaurant and menu

| Check | Request | Expected result |
|---|---|---|
| Restaurant information | `GET /restaurant` | Restaurant name, hours/open status and configured details returned. |
| Offers and delivery | `GET /restaurant/offers`, `GET /restaurant/delivery` | JSON list/object returned, including an empty offers list when there are no active offers. |
| Full menu and categories | `GET /menu`, `GET /menu/categories` | Lists returned; each menu item has an ID, category and price. |
| Menu filters | `GET /menu?available_only=true`, `?dietary=vegetarian`, `?max_price=350`, `?category=<category>` | Every returned dish satisfies the requested filter. |
| Dietary validation | `GET /menu?dietary=not-a-diet` | HTTP 422. |
| Search | `GET /menu/search?q=biryani` and `GET /menu?search=biryani` | Matching items returned; an unknown search term returns an empty list. |
| Search validation | `GET /menu/search` with no `q`, or an empty/overlong query | HTTP 422. |
| Dish details | `GET /menu/{known-id}` | Details include ingredients/allergens and whether allergen data is verified; unverified nutrition is not presented as verified. |
| Unknown dish | `GET /menu/{unknown-id}` | HTTP 404. |

Use the returned menu item `id` and `category_id` in later cart/admin tests; avoid assuming the sample database is unchanged.

### D. Cart, pricing and coupons

Use a customer/admin bearer token. Cart contents are per-user.

| Check | Request | Expected result |
|---|---|---|
| Empty/new cart | `GET /cart` | Empty `items`, zero subtotal/tax/total, and a cart hash. |
| Add available dish | `POST /cart/items` with `{menu_item_id, quantity: 1, notes: ""}` | Item appears with current server-side price and calculated totals. |
| Add same dish again | Repeat add | Quantity increases on the existing line; it does not create a duplicate line. |
| Quantity boundaries | Add quantity 0 or 21; update quantity below 0 or above 20 | HTTP 422. Updating quantity to 0 removes that line. |
| Missing/unavailable dish | Add an unknown item ID or a sold-out item | HTTP 404 for missing dish; HTTP 422 for unavailable dish. |
| Update/remove item | `PATCH /cart/items/{item_id}` with `{quantity: 2}`; then `DELETE /cart/items/{item_id}` | Quantity and totals update; deleting a line removes it. Unknown cart line returns HTTP 404. |
| Clear cart | `DELETE /cart` | Empty cart and zero totals. |
| Quote correctness | Compare cart line totals and subtotal with current menu prices; compare tax, discount and delivery fields with configured rates/thresholds | Totals are computed by the backend, not supplied by the client. Unavailable lines are excluded from subtotal and reported in `unavailable`. |
| Apply valid coupon | `POST /cart/coupon` with `{code: "<active seeded code>"}` and qualifying subtotal | `coupon_code` is set and discount is reflected. |
| Invalid/not-yet-qualifying coupon | Apply an unknown code or a real coupon below its minimum subtotal | HTTP 422 with a useful detail. |
| Remove coupon | `POST /cart/coupon` with `{code: null}` | Coupon and discount are cleared. |
| Cross-user isolation | Read the same cart with another customer token | The second user sees only their own empty cart. |
| Anonymous access | Call cart endpoints without a bearer token | HTTP 401. |

The application caps quantity at 20 per line and at 30 distinct cart lines. Avoid running a 30-line stress case against anything except disposable test data.

### E. Orders and lifecycle

First put an available item in the cart. Use a fresh `idempotency_key` (8–100 characters) for each new order.

| Check | Request | Expected result |
|---|---|---|
| Place valid order | `POST /orders` with idempotency key, delivery address (at least 5 characters) and phone (at least 7 characters) | HTTP 201; order has a number, status `PENDING`, item/price snapshot and calculated totals. Cart’s ordered items are cleared. |
| Idempotent retry | Repeat the same request with the same user and key | HTTP 200 with the original order; no duplicate order/payment is created. |
| Invalid order body | Key shorter than 8, invalid `source`, or too-long values | HTTP 422. |
| Missing address/phone | Omit both request values and profile defaults | HTTP 422 with an address/phone validation detail. |
| Empty cart | Place order with a new key and empty cart | HTTP 422. |
| Unavailable cart item | Mark a cart item unavailable before checkout | HTTP 409; no order is placed until the item is removed. |
| Own order history/details | `GET /orders` and `GET /orders/{order_number}` | The caller sees their order. |
| Order privacy | Use another customer token to request that order | HTTP 404 (not another user’s order data). |
| Customer cancellation | Cancel while order is `PENDING` or `CONFIRMED` | HTTP 200; status becomes `CANCELLED`. |
| Cancellation after progress | Try cancelling after `PREPARING` or later | HTTP 409. |
| Admin status transitions | Move a test order `PENDING → CONFIRMED → PREPARING → READY → OUT_FOR_DELIVERY → DELIVERED` | Each allowed next transition succeeds; invalid/skipped/backward transition returns HTTP 409. |

Use test-only orders; do not trigger real fulfilment. The app uses cash on delivery and does not contact a payment gateway.

### F. Chat, tools and conversation ownership

Chat tests call an external LLM provider when configured, which may incur provider charges. Set a valid `LLM_PROVIDER` credential and test with short prompts.

| Check | Request | Expected result |
|---|---|---|
| Chat without token | `POST /chat/message` | HTTP 401. |
| Invalid message | Empty or over-2000-character message | HTTP 422. |
| Start a chat | `POST /chat/message` with `{"message":"Show me the full menu"}` | `text/event-stream`; events include `session`, streamed `token` events, and `done`. Menu tool activity/UI may also be present. |
| Tool invocation | Ask “Show me the full menu” or “What vegetarian dishes do you have?” | Menu-related tool is invoked and response is based on tool results, not guessed data. |
| Continue a session | Send another message with the returned `session_id` | Same conversation continues; messages appear in session detail. |
| Session list/detail | `GET /chat/sessions`, `GET /chat/sessions/{id}` | Only the caller’s sessions/messages are returned. |
| Session privacy | Request another user’s session ID | HTTP 404. |
| Delete session | `DELETE /chat/sessions/{id}` then fetch it | Delete returns `{ok: true}`; session is no longer accessible. |
| Concurrent message | Send overlapping messages to the same session | One is rejected with HTTP 409 while the session lock is held. |
| Provider failure | Temporarily use a bad test key or unavailable provider | Stream contains a clear error/fallback; backend logs explain the provider failure; no unhandled 500. Restore valid settings after the test. |

To display the stream in PowerShell, use `curl.exe -N` as shown in the chat section above—not PowerShell’s `curl` alias.

### G. Admin menu, order, reporting and logs

Use the seeded admin token. Before mutation tests, save the item/category details you plan to change and restore or soft-delete the test records afterward.

| Check | Request | Expected result |
|---|---|---|
| Dashboard and lists | `GET /admin/stats`, `/admin/orders`, `/admin/menu`, `/admin/categories` | Admin/staff receive JSON results; admin menu includes unavailable items. |
| Create category | `POST /admin/categories` with name/description/sort order | HTTP 201; category appears in the admin list. |
| Duplicate category | Create the same category name again | HTTP 409. |
| Update category | `PATCH /admin/categories/{id}` | Updated fields are returned. Unknown ID returns HTTP 404. |
| Delete non-empty category | Delete a category containing menu items | HTTP 409. |
| Delete empty category | Delete a disposable empty category | `{ok: true}`; category is soft-deleted. |
| Create menu item | `POST /admin/menu` using a real `category_id` and valid required fields | HTTP 201; dish appears in public menu and details. |
| Invalid menu item | Invalid category, missing required fields, price <= 0 or > 10000, spice outside 0–3 | HTTP 422. |
| Update item / availability | `PATCH /admin/menu/{id}` and `/availability` | Changes appear in subsequent public/admin menu reads. |
| Soft-delete item | `DELETE /admin/menu/{id}` on a disposable test dish | `{ok: true}`; dish no longer appears in public menu. |
| Sales report bounds | `GET /admin/reports/sales?days=7`, then `days=0` or `91` | Valid period returns series/totals; invalid period returns HTTP 422. |
| Tool/audit logs | `GET /admin/tool-logs`, `/admin/audit-logs` after login or a tool call | Admin receives records; filters/pagination work. |
| RAG reindex | `POST /admin/rag/reindex` | Returns counts for chunks embedded/removed; no provider error when configured. |
| Staff/admin boundary | Repeat admin-only menu CRUD and log reads with staff/customer tokens | HTTP 403 for disallowed role; authorized admin/staff operations work per endpoint access. |

### H. Run and record results

For each checklist row, record: **Pass/Fail**, endpoint/request, actual status, short response detail (remove tokens and personal data), and any relevant backend log. A case passes only when both the status and the resulting state/data match the expected behavior.

Suggested run order:

1. Startup/health and public menu.
2. Register a disposable customer; verify validation and sign-in behavior.
3. Test menu filters, then cart and pricing.
4. Place one disposable order; verify idempotency, privacy and allowed/denied lifecycle transitions.
5. Test customer chat and session ownership if an LLM provider is configured.
6. Test admin/staff authorization and menu/report/log endpoints using provisioned test roles.
7. Cancel eligible test orders and clean up disposable menu/category records.

Do not paste `.env` contents, bearer tokens, API keys, passwords, customer addresses, or phone numbers into bug reports. The full machine-readable contract is available at `$base/api/openapi.json`; use it to confirm request fields if the API schema changes.
