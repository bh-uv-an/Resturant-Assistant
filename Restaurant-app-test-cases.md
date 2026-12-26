# Agentic AI Restaurant Platform — test cases and results

Run: 21 Dec 2026 UTC; local Docker Compose app at localhost:8080 in Chrome and the existing backend container. This is an initial functional checklist, not proof of exhaustive coverage.
PASS = observed; FAIL = observed defect; NOT RUN = planned, not verified. No order or payment was submitted. The temporary Paneer Tikka quantity was returned to zero.

## Findings
- FAIL: Chicken 65 and Mango Kulfi images are blank.
- Chicken 65 also broken in admin Menu; image cause unknown.
- Review: tests/live_api/test_live_api.py contains an apparent hardcoded admin credential. Rotate it if active and remove it from source.
- Live suite not run: it targets a public preview and creates test users; isolate it before execution.
- Backend container pytest: 4 passed, 3 warnings (1.55 s).
- Host pytest unavailable: base Python has no pytest module.
- Image may not contain the latest working-tree edits.
- Command: docker compose exec backend python -m pytest -v -n 0
- Warnings: LangGraph, multipart import, Google Python 3.11 support.

## Observed cases
- PASS S01: Landing page, closed indicator and menu rendered.
- PASS S02: Chicken search returned four chicken dishes.
- PASS S03: Desserts filter showed Gulab Jamun and Mango Kulfi.
- PASS S04: Guest Add redirected to login with a prompt.
- PASS S05: Saved admin sign-in opened the overview.
- PASS S06: Paneer Tikka add, 1 to 2, 2 to 1 and remove worked.
- PASS S07: Admin Orders showed a cancelled order; Pending showed none.
- PASS S08: Admin Menu list and AI waiter drawer opened.
- PASS M02: zzz-no-match-123 showed no dishes; Clear filters restored the list.
- PASS S09: Veg only + CHICKEN showed no match; toggling it off returned four chicken dishes.
- PASS S10: Gulab Jamun details showed ingredients and dairy/gluten allergens; Escape closed it.
- NOT RUN: A fresh live AI answer was not requested.

## Automated cases (container)
- PASS: Supported LangChain model factories build.
- PASS: Customer menu tools are registered.
- PASS: LangGraph preserves stream and tool events.
- PASS: Get-or-create atomically creates a user cart.

## Remaining cases — NOT RUN
- M01: Other partial and ingredient queries and case variations filter correctly.
- M03: Other categories and Veg-only across all dishes return only matches.
- M04: Other combined filters, unavailable items and API-error states behave correctly.
- M05: Prices, descriptions, allergens, spice and images match menu data.
- A01: Registration valid, duplicate and invalid fields show correct outcomes.
- A02: Invalid credentials, expired session and logout deny protected access.
- A03: Customer cannot access admin or another user's data.
- C01: Cart survives refresh, isolates users and updates totals for quantities.
- C02: Invalid or unavailable items and zero/negative quantities are rejected.
- C03: Coupons: valid, invalid, expired and threshold boundaries resolve correctly.
- C04: Subtotal, discount, GST, delivery and rounding equal the server quote.
- C05: Empty cart, closed restaurant and changed cart cannot be ordered silently.
- O01: Checkout validates required details and previews the exact order total.
- O02: Confirmation places one order with correct snapshots; retry is idempotent.
- O03: Customer history/detail is private and reflects current status.
- O04: Allowed order transitions and cancellation work; invalid transitions fail.
- P01: Payment success, failure, retry and duplicate callbacks reconcile once.
- D01: Dine-in table selection/occupancy and invalid table handling are correct.
- D02: Concurrent table claims cannot double-book; release restores availability.
- AD01: Admin creates, edits, disables and deletes menu/category data correctly.
- AD02: Availability changes reach storefront and AI; historical orders keep snapshots.
- AD03: Dashboard, sales reports and filters agree with known orders.
- AD04: Staff actions, role permissions and agent logs are accurate and isolated.
- AI01: Ask menu/allergen questions; answer matches current menu data.
- AI02: Stream, tool events, errors and session history display in order.
- AI03: Cart tool follows the request; order needs explicit, unchanged confirmation.
- AI04: Missing provider, timeout and interrupted stream fail visibly without duplicates.
- AI05: Sessions are private; role-restricted tools cannot be invoked by customer.
- X01: Keyboard, mobile layout, API outage, retries and concurrent edits remain usable.
