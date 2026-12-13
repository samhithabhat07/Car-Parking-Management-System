# PARKFLOW — Smart Parking Operations

## Files

- `gui.py` — Tkinter desktop GUI using the existing `car_parking` database.
- `requirements.txt` — Python dependency.

The GUI uses the existing five tables: `customers`, `vehicles`, `parking_slots`, `parking_records`, and `payments`. It does **not** create, rename, or alter tables.

## Install on Windows (VS Code)

1. Keep `gui.py` in the same folder as your existing project files.
2. Open that folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Create a virtual environment (recommended):

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

5. Install the dependency:

   ```powershell
   python -m pip install -r requirements.txt
   ```

6. Ensure MySQL is running and your existing `car_parking` database is available.
7. Set your MySQL password for this terminal session (replace the example with your real password):

   ```powershell
   $env:MYSQL_PASSWORD = "your_mysql_password"
   ```

   Optional settings, if your connection differs from localhost/root:

   ```powershell
   $env:MYSQL_HOST = "localhost"
   $env:MYSQL_USER = "root"
   $env:MYSQL_DATABASE = "car_parking"
   ```

8. Launch:

   ```powershell
   python gui.py
   ```

If your MySQL account has an empty password, leave `MYSQL_PASSWORD` unset. Do not put a real password into a file that you share or commit.

## Pages and database usage

- **Overview** — live SQL counts for vehicles, customers, active/completed sessions, available slots, successful-payment revenue, unpaid completed sessions, currently parked vehicles and recent payments.
- **Vehicle Records** — search and view vehicles, register a vehicle into an available compatible slot, edit vehicle details, and delete only when foreign keys permit.
- **Customer Management** — search, add, edit, and delete customers; related records are protected by database constraints.
- **Parking Slots** — view live slot occupancy; add/edit/delete slots subject to MySQL constraints.
- **Parking Sessions** — search sessions and record vehicle exits. Exit calculation uses the existing rates and ceiling-to-whole-hours rule.
- **Payments** — list payment history and record payment for a completed unpaid session. The current project logic records a full-fee payment only; partial payments are not introduced.
- **Payment Receipts** — load an existing payment by ID and save a text receipt to a chosen location.
- **Reports** — live totals and recent transactions.

## Preserved rules

- Database name defaults to `car_parking`.
- Two-wheeler rate: ₹20/hour.
- Car/SUV rate: ₹50/hour.
- Partial hours are rounded up; minimum billed duration is one hour.
- Vehicle entry updates the parking session and slot status within a transaction.
- Vehicle exit completes the session, records the fee and timestamps, and frees the slot within a transaction.
- Payments use `Cash`, `UPI`, or `Card` and the existing `Successful` status.
- SQL values supplied by the user use parameterized queries.
- The GUI asks before deleting customers, vehicles, or slots and does not manually remove historical rows.

## Important compatibility notes

1. This GUI is based on the saved `main_fixed.py` project code and its referenced table/column names. The GUI does not import or execute terminal `input()` functions.
2. It does not generate a new schema. If your local database differs from the schema expected by `main_fixed.py`, a page may show a clear SQL error; do not run a schema reset to fix that.
3. The existing schema does not define a separate receipt table or a receipt file convention. Receipts are generated from real payment/session/customer records and saved as text only when you choose a path.
4. Payment logic in the original project expects one successful payment per completed parking record. The GUI therefore prevents duplicate successful payments and requires the full recorded fee.
5. The saved `main_fixed.py` appears to be the source available for this implementation. Before final submission, compare it with the exact `main.py` currently in your project folder and test against your own MySQL database.

## Safe test checklist

Use an existing test vehicle/customer or create a clearly labelled test record. Avoid deletion tests on production/history data.

- [ ] Launch `python gui.py`; confirm the database indicator says connected.
- [ ] Overview: compare totals and revenue with the existing console option 14.
- [ ] Customer Management: add a test customer; search and edit it.
- [ ] Parking Slots: confirm slot status matches MySQL; add a test slot only if appropriate.
- [ ] Vehicle Records: register a test vehicle and confirm a compatible available slot becomes occupied.
- [ ] Parking Sessions: confirm the new session is Active; record its exit and verify Completed status, fee, exit time, and slot availability.
- [ ] Payments: record the full fee using a test method and verify one successful row in `payments`.
- [ ] Payment Receipts: load that payment ID and save the receipt as `.txt`.
- [ ] Reports: verify revenue increases by the successful payment amount only.
- [ ] Try deleting a historical/occupied vehicle or slot only if you are deliberately testing foreign-key protection on safe test data.
