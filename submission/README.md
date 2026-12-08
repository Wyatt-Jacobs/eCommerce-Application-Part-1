# GrabSomeMore – Django eCommerce (Part 1)

Vendors create stores and products; buyers browse, add to a session-based cart, check out
(invoice emailed) and leave verified / unverified reviews.

## Run it
```bash
pip install -r requirements.txt        # (mysqlclient only needed for MariaDB)
python manage.py makemigrations eCommerce
python manage.py migrate               # also creates the Vendors and Buyers groups
python manage.py createsuperuser       # optional – for /admin
python manage.py runserver
```
Open http://127.0.0.1:8000/ and register as a **buyer** or **vendor**.
Emails (invoices, password resets) print in the terminal running `runserver`.

## Using MariaDB
Create a database, then set environment variables before migrating:
```bash
export DB_ENGINE=mysql DB_NAME=ecommerce_db DB_USER=myuser DB_PASSWORD=mypass DB_HOST=localhost
python manage.py migrate
```
(Without `DB_ENGINE=mysql` the project uses SQLite so it runs anywhere.)

## Real emails (SMTP)
```bash
export EMAIL_BACKEND=smtp EMAIL_HOST_USER=you@gmail.com EMAIL_HOST_PASSWORD=app-password
```
Credentials are read from environment variables, never stored in the code.

## Tests
`python manage.py test` – covers registration/groups, permissions, cart, checkout + invoice,
verified reviews and the password-reset flow (single use, expiry).

## Roles & permissions
| Group   | Permissions |
|---------|-------------|
| Vendors | add/change/delete/view Store and Product, view Review |
| Buyers  | view Store/Product/Review, add/change Review, add/view Order |

Groups are created automatically after `migrate` (see `eCommerce/apps.py`).
Views check permissions with `permission_required(...)` (login first, then `has_perm`), and
vendors can only edit/delete **their own** stores and products.
