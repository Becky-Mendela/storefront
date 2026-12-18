# Storefront

A REST API for an online store, built with Django and Django REST Framework.
It covers products, collections, carts, orders, customers and reviews, with JWT login.

## What I added

**Bug fixes**
- **Placing an order always failed.** A typo deleted the cart by the literal text `'cart_id'` instead of the real ID, which raised an error and rolled back every order. Fixed, with tests.
- **Customer order history showed the wrong customer.** It used the user's ID as the customer's ID and ignored the ID in the URL. It now looks up the right customer, and only lets customers see their own history (staff need the "Can view history" permission).
- **Requests for missing products or carts crashed with 500 errors**, and failed image uploads left stray files on disk. They now return `404 Not Found`, including for badly formatted IDs.

**Security**
- **Reviews and product images were open to anyone.** Visitors who weren't logged in could edit or delete them. Product images are now staff-only. Reviews are linked to the account that wrote them: authors can edit or delete their own, and staff can moderate any.
- **Review names can't be faked.** A review's name now comes from the author's account instead of free text, so nobody can post as "Store Manager" or as another customer.
- **Secrets moved out of the code.** The secret key and database password now live in a `.env` file that is never committed, with `.env.example` documenting the settings.

**New feature**
- **Order confirmation emails.** After an order is saved, a Celery background task emails the customer a summary of their items. It's queued with `transaction.on_commit`, so a failed order never sends an email, and if Redis is down the order still succeeds and admins get an error report.

**Testing and tidying**
- **52 new pytest tests** (57 in total) covering orders, carts, customer history, reviews, product images, permissions and the email feature. They test behaviour through the API, the way a real client would.
- Completed `requirements.txt`, added a `.gitignore`, and switched the tests to the project's custom `User` model.

## Requirements

- Python 3.14
- MySQL (database `storefront3`)
- Redis, for Celery background tasks such as order confirmation emails
- A local SMTP server on port 2525 in development, to catch emails (see [Background tasks and email](#background-tasks-and-email))

## Setup

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

2. Install packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill in the values:

   ```bash
   cp .env.example .env
   ```

   | Variable | What it is |
   |---|---|
   | `DJANGO_SECRET_KEY` | Django's secret key: a long random string |
   | `DB_PASSWORD` | Password for the MySQL user `django_user` |

   Never commit `.env`. It is listed in `.gitignore`.

4. Create the database tables:

   ```bash
   python manage.py migrate
   ```

5. Optional: load sample collections and products. This only works on an empty database, because the sample data uses fixed IDs.

   ```bash
   python manage.py seed_db
   ```

6. Optional: create an admin account for `/admin/`:

   ```bash
   python manage.py createsuperuser
   ```

7. Start the server:

   ```bash
   python manage.py runserver
   ```

   The API is now at `http://127.0.0.1:8000/store/`.

## Main endpoints

| URL | Purpose | Who can use it |
|---|---|---|
| `/store/products/` | Products, with filtering, search, ordering and pagination | Anyone can read; staff can change |
| `/store/products/{id}/reviews/` | Product reviews | Anyone can read; logged-in users can post; authors and staff can edit or delete |
| `/store/products/{id}/images/` | Product images | Anyone can read; staff can upload, change or delete |
| `/store/collections/` | Collections | Anyone can read; staff can change |
| `/store/carts/` and `/store/carts/{id}/items/` | Shopping carts | Anyone; no login needed |
| `/store/orders/` | Orders | Logged-in users see their own; staff see all |
| `/store/customers/me/` | The logged-in customer's profile | Logged-in users |
| `/store/customers/{id}/history/` | A customer's order history | The customer, or staff with the "Can view history" permission |
| `/auth/users/` | Sign up | Anyone |
| `/auth/jwt/create/` | Log in and get a token | Anyone |
| `/admin/` | Admin site | Staff |

To call endpoints that need a login, send the access token from `/auth/jwt/create/` in a header:

```
Authorization: JWT <access token>
```

## Running tests

```bash
pytest
```

Tests live in `store/tests/`. They create a temporary MySQL database, `test_storefront3`, so the MySQL user needs permission to create it:

```sql
GRANT ALL PRIVILEGES ON test_storefront3.* TO 'django_user'@'localhost';
```

## Background tasks and email

Celery runs background tasks, using Redis as its message broker. Start Redis first, then run these in separate terminals:

```bash
celery -A storefront worker
celery -A storefront beat
```

- `worker` runs the tasks, including sending **order confirmation emails** (see below).
- `beat` sends scheduled tasks, which are set in `CELERY_BEAT_SCHEDULE` in `storefront/settings.py`.

### Order confirmation emails

When a customer places an order, the worker emails them a confirmation listing their items.

- Task: `send_order_confirmation` in `store/tasks.py`
- Template: `store/templates/emails/order_confirmation.html`

The email is queued only once the order is saved. If Redis is down, the order still succeeds, and the site admins get an error report instead. If the worker isn't running, emails wait in Redis and are sent once it starts.

In development, email goes to an SMTP server on `localhost:2525` (set in `MAILERS` in `storefront/settings.py`). Run a local mail catcher there to see emails in your browser instead of delivering them, for example:

```bash
docker run --rm -p 2525:25 -p 5000:80 rnwood/smtp4dev    # inbox at http://localhost:5000
```

## Project structure

| App | Purpose |
|---|---|
| `store` | The main API: products, collections, carts, orders, customers and reviews |
| `core` | Custom `User` model (unique email) and the glue between apps |
| `tags` | Generic tags that can be attached to any model |
| `likes` | Generic likes that link a user to any model |
