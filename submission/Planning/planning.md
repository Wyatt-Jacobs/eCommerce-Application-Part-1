# Planning – GrabSomeMore eCommerce

## 1. Requirements
**Users**
- **Visitor** (not logged in): can only see the home page, register, log in, reset a password.
- **Buyer**: browses stores/products, manages a cart, checks out, views own orders, reviews products.
- **Vendor**: creates/edits/deletes own stores; adds/edits/removes/views products in own stores.
- **Admin** (superuser): Django admin panel for all data.

**Functional requirements**
1. Register / log in / log out as buyer or vendor (password strength validated, unique username/email).
2. Vendors: store CRUD, product CRUD (own items only).
3. Buyers: view products from any store, cart (session), checkout, review.
4. Checkout: reduce stock, create Order + OrderItems (price snapshot), empty cart, email invoice.
5. Reviews: *verified* if the user has an OrderItem for that product, otherwise *unverified*.
6. Forgotten password: emailed single-use link containing a token; token expires.
7. Relational DB (MariaDB) + migrations.
8. Authentication and permissions on every view.

## 2. UI layout (user experience)
- Shared navigation bar; links change with role (Products, Stores, My stores, Cart, My orders, Log out).
- Home → greeting + next action for the role.
- Product list (table) → Product page (details, add-to-cart form, reviews with Verified badge, review form).
- Store page → product table with Edit/Delete for the owner only.
- Cart page → table with line totals, Remove, Checkout button.
- Flash messages for success/error feedback; confirmation page before any delete.
- Forms show field-level errors (e.g. weak password).

## 3. Access control & data security
- Passwords hashed by Django; strength checked with Django's password validators.
- Groups **Vendors** / **Buyers** hold permissions; views use login + `has_perm` checks (403 page otherwise).
- Ownership checks: `get_object_or_404(..., vendor=request.user)` so vendors cannot touch each other's data.
- CSRF tokens on all forms; state-changing actions are POST-only.
- Reset tokens: random (`secrets`), only the SHA-256 **hash** stored, expire after 15 min, single use,
  and the "forgot password" page never reveals whether an email exists.
- Email/database credentials come from environment variables, not source code.
- `next` redirect after login is restricted to local URLs (no open redirect).

## 4. Planning for failure
| Situation | Behaviour |
|-----------|-----------|
| Invalid form input | Form re-displayed with error messages, nothing saved |
| Non-numeric / <1 quantity | Defaults to 1 |
| Quantity > stock (add or at checkout) | Rejected with message; checkout is one DB transaction and rolls back fully |
| Empty cart checkout | Message, no order created |
| Product deleted while in cart | Skipped in cart display; checkout fails safely with message |
| Unauthorised access | Anonymous → login page; wrong role → 403 page; other vendor's object → 404 |
| Email cannot be sent | Order still saved; user warned that the invoice email failed |
| Expired / used / invalid reset token | "Link invalid or expired" page with link to request a new one |
| Product removed after purchase | OrderItem keeps name and price (SET_NULL), history preserved |

## 5. Data model
User(Django) 1─* Store 1─* Product ; User 1─* Order 1─* OrderItem *─1 Product ;
Product 1─* Review *─1 User (unique per user+product) ; User 1─* ResetToken.

## 6. Program sequence
Login: form → `authenticate()` → success: `login()` (user id in session) → home; failure: login page + error.
Change store info: request → login check → permission check → ownership check → save → success page / error page.
