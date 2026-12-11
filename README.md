# InventoryPro | Enterprise Inventory System

A local portfolio prototype for manufacturing inventory operations, built with Python, Flask, SQLite, SQLAlchemy, HTML, CSS and JavaScript.

## Features
- Administrator and employee roles, password hashing and CSRF protection
- Product creation, editing, search and deletion when stock is zero
- Supplier creation and listing
- Stock-in/out with negative-stock prevention and transaction history
- Inventory valuation, low-stock alerts and category stock chart
- CSV export and a basic automated integration test

## Windows setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-demo
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000. Local demo accounts: `admin` or `employee`, password `Inventory123!`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Limitations
This is an educational prototype with shared inventory, local demo credentials and SQLite. Do not deploy it publicly without replacing demo credentials, configuring a persistent secret, and adding production security, migrations and more tests. Supplier editing/deletion and user administration are future improvements. Sample stock is fictional.
## Application Screenshots

### Inventory Dashboard
![Dashboard](screenshots/dashboard.png)

### Product Management
![Products](screenshots/products.png)

### Supplier Management
![Suppliers](screenshots/suppliers.png)

### Stock Transactions
![Transactions](screenshots/transactions.png)