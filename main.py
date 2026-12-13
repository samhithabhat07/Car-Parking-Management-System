"""
================================================================================
CAR PARKING MANAGEMENT SYSTEM
================================================================================

Key Modules:
- Customer & Vehicle Registration
- Real-time Parking Slot Allocation & Status Tracking
- Vehicle Entry & Exit Workflow with Automated Duration & Fee Calculation
- Simulated Payment Processing (Cash / UPI / Card)
- Parking Records History & Comprehensive Analytics Dashboard
================================================================================
"""

import math
import os
import sys
from datetime import datetime
import mysql.connector
from mysql.connector import Error

# ==============================================================================
# 1. DATABASE CONFIGURATION & HOURLY PARKING RATES
# ==============================================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": os.getenv("MYSQL_PASSWORD", ""),  # Set MYSQL_PASSWORD or enter it when prompted
    "database": "car_parking"
}

# Hourly parking rates (in Indian Rupees - INR)
RATE_TWO_WHEELER = 20.0   # Rate for Bikes, Scooters, etc.
RATE_FOUR_WHEELER = 50.0  # Rate for Cars, SUVs, Sedans, etc.


# ==============================================================================
# 2. DATABASE CONNECTION & HELPER FUNCTIONS
# ==============================================================================

def get_connection():
    """
    Establishes and returns a connection to the MySQL database.
    If the default password fails, prompts the user interactively.
    """
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        # If access was denied due to placeholder password, allow terminal input
        if e.errno == 1045:  # Access denied for user
            print("\n" + "=" * 60)
            print(" [!] Database Authentication Notice")
            print(" MySQL rejected the configured password.")
            print("=" * 60)
            pwd = input(" Enter your MySQL root password (or press Enter to cancel): ").strip()
            if pwd:
                DB_CONFIG["password"] = pwd
                try:
                    connection = mysql.connector.connect(**DB_CONFIG)
                    print(" [✓] Successfully connected to MySQL database!")
                    return connection
                except Error as err:
                    print(f" [✗] Connection failed: {err}")
                    return None
        elif e.errno == 1049:  # Unknown database 'car_parking'
            print("\n [!] Database 'car_parking' not found!")
            print(" Please execute the 'car_parking.sql' script in MySQL Workbench or CLI first.")
            return None
        else:
            print(f"\n [✗] Database Connection Error ({e.errno}): {e.msg}")
            return None


def print_banner(title):
    """Prints a styled header banner for each menu section."""
    print("\n" + "=" * 60)
    print(f"  {title.upper()}")
    print("=" * 60)


def print_table(headers, rows):
    """
    Renders tabular data cleanly in the terminal with dynamic column widths.
    """
    if not rows:
        print("\n [i] No records found.")
        return

    # Calculate column widths
    col_widths = [len(str(h)) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            val_str = str(cell) if cell is not None else "-"
            if len(val_str) > col_widths[idx]:
                col_widths[idx] = len(val_str)

    # Print Header
    header_line = " | ".join(f"{str(headers[i]).ljust(col_widths[i])}" for i in range(len(headers)))
    sep_line = "-+-".join("-" * col_widths[i] for i in range(len(headers)))
    print("\n " + header_line)
    print(" " + sep_line)

    # Print Rows
    for row in rows:
        row_line = " | ".join(f"{(str(cell) if cell is not None else '-').ljust(col_widths[i])}" for i, cell in enumerate(row))
        print(" " + row_line)
    print(" " + sep_line)
    print(f" Total Records: {len(rows)}\n")


# ==============================================================================
# OPTION 1: VIEW ALL REGISTERED VEHICLES
# ==============================================================================

def view_all_vehicles():
    """Fetches and displays all registered vehicles along with customer details."""
    print_banner("Option 1: View All Registered Vehicles")
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    query = """
        SELECT 
            v.vehicle_id,
            v.vehicle_number,
            v.vehicle_type,
            v.vehicle_model,
            c.customer_name,
            c.phone,
            DATE_FORMAT(v.entry_time, '%Y-%m-%d %H:%i') AS entry_dt,
            IFNULL(DATE_FORMAT(v.exit_time, '%Y-%m-%d %H:%i'), 'Currently Parked') AS exit_dt
        FROM vehicles v
        JOIN customers c ON v.customer_id = c.customer_id
        ORDER BY v.vehicle_id DESC;
    """
    try:
        cursor.execute(query)
        records = cursor.fetchall()
        headers = ["ID", "Vehicle No", "Type", "Model", "Owner Name", "Phone", "Entry Time", "Exit Time"]
        print_table(headers, records)
    except Error as e:
        print(f" [✗] Error retrieving vehicles: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 2: REGISTER VEHICLE FOR PARKING (ENTRY WORKFLOW)
# ==============================================================================

def register_vehicle():
    """
    Registers a customer, records vehicle details, checks slot availability,
    assigns a slot, creates an active parking record, and updates slot status
    using a safe database transaction.
    """
    print_banner("Option 2: Register Vehicle for Parking")
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    try:
        # Step 1: Customer Details
        print(" --- Customer Information ---")
        phone = input(" Enter Customer Phone (10 digits): ").strip()
        if not phone.isdigit() or len(phone) < 10:
            print(" [✗] Invalid phone number. Registration aborted.")
            return

        cursor.execute("SELECT customer_id, customer_name, email, address FROM customers WHERE phone = %s;", (phone,))
        existing_cust = cursor.fetchone()

        if existing_cust:
            customer_id = existing_cust[0]
            print(f" [✓] Existing Customer Found: {existing_cust[1]} (ID: {customer_id})")
        else:
            name = input(" Enter Customer Name: ").strip()
            if not name:
                print(" [✗] Customer name cannot be empty.")
                return
            email = input(" Enter Email Address (optional): ").strip() or None
            address = input(" Enter Address (optional): ").strip() or None

            cursor.execute(
                "INSERT INTO customers (customer_name, phone, email, address) VALUES (%s, %s, %s, %s);",
                (name, phone, email, address)
            )
            customer_id = cursor.lastrowid
            print(f" [✓] New Customer registered successfully with ID: {customer_id}")

        # Step 2: Vehicle Details
        print("\n --- Vehicle Information ---")
        veh_num = input(" Enter Vehicle Registration No (e.g., KA-01-AB-1234): ").strip().upper()
        if not veh_num:
            print(" [✗] Vehicle registration number is required.")
            return

        # Check if this vehicle is ALREADY parked actively
        check_active_query = """
            SELECT pr.record_id, ps.slot_number, pr.entry_time
            FROM parking_records pr
            JOIN vehicles v ON pr.vehicle_id = v.vehicle_id
            JOIN parking_slots ps ON pr.slot_id = ps.slot_id
            WHERE v.vehicle_number = %s AND pr.parking_status = 'Active';
        """
        cursor.execute(check_active_query, (veh_num,))
        active_rec = cursor.fetchone()
        if active_rec:
            print(f" [!] Warning: Vehicle {veh_num} is ALREADY parked in slot {active_rec[1]} since {active_rec[2]}.")
            print(" [!] Please record exit for this vehicle before parking it again.")
            return

        print(" Select Vehicle Type:")
        print("  1. Two-Wheeler (Bike / Scooter)")
        print("  2. Car")
        print("  3. SUV")
        type_choice = input(" Enter choice (1/2/3): ").strip()
        if type_choice == '1':
            veh_type = "Two-Wheeler"
            required_slot_type = "Two-Wheeler"
        elif type_choice == '2':
            veh_type = "Car"
            required_slot_type = "Four-Wheeler"
        elif type_choice == '3':
            veh_type = "SUV"
            required_slot_type = "Four-Wheeler"
        else:
            print(" [✗] Invalid vehicle type selection.")
            return

        veh_model = input(" Enter Vehicle Model (e.g., Honda City / Activa): ").strip()
        entry_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Check if vehicle exists in vehicles table
        cursor.execute("SELECT vehicle_id FROM vehicles WHERE vehicle_number = %s;", (veh_num,))
        existing_veh = cursor.fetchone()

        if existing_veh:
            vehicle_id = existing_veh[0]
            cursor.execute(
                "UPDATE vehicles SET customer_id = %s, vehicle_type = %s, vehicle_model = %s, entry_time = %s, exit_time = NULL WHERE vehicle_id = %s;",
                (customer_id, veh_type, veh_model, entry_time, vehicle_id)
            )
        else:
            cursor.execute(
                "INSERT INTO vehicles (customer_id, vehicle_number, vehicle_type, vehicle_model, entry_time) VALUES (%s, %s, %s, %s, %s);",
                (customer_id, veh_num, veh_type, veh_model, entry_time)
            )
            vehicle_id = cursor.lastrowid

        # Step 3: Find and Select Compatible Available Parking Slot
        cursor.execute(
            "SELECT slot_id, slot_number, slot_type FROM parking_slots WHERE slot_type = %s AND slot_status = 'Available' ORDER BY slot_id ASC;",
            (required_slot_type,)
        )
        avail_slots = cursor.fetchall()

        if not avail_slots:
            print(f"\n [✗] Sorry! No available parking slots for type '{required_slot_type}'.")
            print(" [!] Parking registration cannot proceed at this time.")
            conn.rollback()
            return

        print(f"\n Available Slots for {required_slot_type}:")
        for s in avail_slots:
            print(f"  -> Slot ID: {s[0]} | Slot Number: {s[1]}")

        chosen_slot_input = input("\n Enter Slot Number to assign (or press Enter for first available): ").strip().upper()
        selected_slot = None

        if chosen_slot_input:
            for s in avail_slots:
                if s[1].upper() == chosen_slot_input:
                    selected_slot = s
                    break
            if not selected_slot:
                print(" [✗] Selected slot is invalid or not available.")
                conn.rollback()
                return
        else:
            selected_slot = avail_slots[0]

        slot_id = selected_slot[0]
        slot_number = selected_slot[1]

        # Step 4: Atomic Transaction: Create Parking Record & Mark Slot Occupied

        cursor.execute(
            """INSERT INTO parking_records (vehicle_id, slot_id, entry_time, parking_fee, parking_status)
               VALUES (%s, %s, %s, 0.00, 'Active');""",
            (vehicle_id, slot_id, entry_time)
        )
        record_id = cursor.lastrowid

        cursor.execute(
            "UPDATE parking_slots SET slot_status = 'Occupied' WHERE slot_id = %s;",
            (slot_id,)
        )

        conn.commit()

        # Print Parking Ticket Receipt
        print("\n" + "*" * 50)
        print("          PARKING ENTRY TICKET")
        print("*" * 50)
        print(f" Ticket / Record ID : {record_id}")
        print(f" Vehicle Number     : {veh_num}")
        print(f" Vehicle Type       : {veh_type} ({veh_model})")
        print(f" Customer Name      : {existing_cust[1] if existing_cust else name}")
        print(f" Assigned Slot      : {slot_number} ({required_slot_type})")
        print(f" Entry Timestamp    : {entry_time}")
        print(f" Hourly Rate        : Rs. {RATE_TWO_WHEELER if required_slot_type == 'Two-Wheeler' else RATE_FOUR_WHEELER}/hr")
        print("*" * 50)
        print(" [✓] Vehicle successfully registered and parked!\n")

    except Error as e:
        conn.rollback()
        print(f" [✗] Database error occurred during registration: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 3: SEARCH VEHICLE
# ==============================================================================

def search_vehicle():
    """Searches for a vehicle by Vehicle Number or Customer Name."""
    print_banner("Option 3: Search Vehicle Records")
    conn = get_connection()
    if not conn:
        return

    print(" Search Criteria:")
    print("  1. Search by Vehicle Number")
    print("  2. Search by Customer Name")
    choice = input(" Enter your choice (1/2): ").strip()

    cursor = conn.cursor()
    try:
        if choice == '1':
            num = input(" Enter Vehicle Number (full or partial): ").strip().upper()
            query = """
                SELECT 
                    v.vehicle_number,
                    v.vehicle_type,
                    v.vehicle_model,
                    c.customer_name,
                    c.phone,
                    IFNULL(ps.slot_number, 'None') AS slot_no,
                    IFNULL(pr.parking_status, 'Not Active') AS current_status,
                    DATE_FORMAT(v.entry_time, '%Y-%m-%d %H:%i') AS entry_dt
                FROM vehicles v
                JOIN customers c ON v.customer_id = c.customer_id
                LEFT JOIN parking_records pr ON v.vehicle_id = pr.vehicle_id AND pr.parking_status = 'Active'
                LEFT JOIN parking_slots ps ON pr.slot_id = ps.slot_id
                WHERE v.vehicle_number LIKE %s;
            """
            cursor.execute(query, (f"%{num}%",))
        elif choice == '2':
            name = input(" Enter Customer Name (full or partial): ").strip()
            query = """
                SELECT 
                    v.vehicle_number,
                    v.vehicle_type,
                    v.vehicle_model,
                    c.customer_name,
                    c.phone,
                    IFNULL(ps.slot_number, 'None') AS slot_no,
                    IFNULL(pr.parking_status, 'Not Active') AS current_status,
                    DATE_FORMAT(v.entry_time, '%Y-%m-%d %H:%i') AS entry_dt
                FROM vehicles v
                JOIN customers c ON v.customer_id = c.customer_id
                LEFT JOIN parking_records pr ON v.vehicle_id = pr.vehicle_id AND pr.parking_status = 'Active'
                LEFT JOIN parking_slots ps ON pr.slot_id = ps.slot_id
                WHERE c.customer_name LIKE %s;
            """
            cursor.execute(query, (f"%{name}%",))
        else:
            print(" [✗] Invalid choice.")
            return

        rows = cursor.fetchall()
        headers = ["Vehicle No", "Type", "Model", "Owner", "Phone", "Active Slot", "Status", "Entry Time"]
        print_table(headers, rows)

    except Error as e:
        print(f" [✗] Search failed: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 4: UPDATE CUSTOMER OR VEHICLE DETAILS
# ==============================================================================

def update_customer_or_vehicle():
    """Allows updating customer contact information or vehicle specifications."""
    print_banner("Option 4: Update Customer or Vehicle Details")
    conn = get_connection()
    if not conn:
        return

    print(" What would you like to update?")
    print("  1. Update Customer Details")
    print("  2. Update Vehicle Details")
    choice = input(" Enter choice (1/2): ").strip()

    cursor = conn.cursor()
    try:
        if choice == '1':
            phone = input(" Enter Customer Phone Number: ").strip()
            cursor.execute("SELECT customer_id, customer_name, phone, email, address FROM customers WHERE phone = %s;", (phone,))
            cust = cursor.fetchone()
            if not cust:
                print(" [✗] Customer not found with this phone number.")
                return

            print(f"\n Current Details: Name={cust[1]}, Phone={cust[2]}, Email={cust[3]}, Address={cust[4]}")
            print(" (Press Enter to keep current value)")

            new_name = input(f" New Name [{cust[1]}]: ").strip() or cust[1]
            new_phone = input(f" New Phone [{cust[2]}]: ").strip() or cust[2]
            new_email = input(f" New Email [{cust[3]}]: ").strip() or cust[3]
            new_addr = input(f" New Address [{cust[4]}]: ").strip() or cust[4]

            cursor.execute(
                """UPDATE customers 
                   SET customer_name = %s, phone = %s, email = %s, address = %s 
                   WHERE customer_id = %s;""",
                (new_name, new_phone, new_email, new_addr, cust[0])
            )
            conn.commit()
            print(" [✓] Customer details updated successfully!")

        elif choice == '2':
            veh_num = input(" Enter Vehicle Number: ").strip().upper()
            cursor.execute("SELECT vehicle_id, vehicle_number, vehicle_type, vehicle_model FROM vehicles WHERE vehicle_number = %s;", (veh_num,))
            veh = cursor.fetchone()
            if not veh:
                print(" [✗] Vehicle not found.")
                return

            print(f"\n Current Details: Number={veh[1]}, Type={veh[2]}, Model={veh[3]}")
            print(" (Press Enter to keep current value)")

            new_type = input(f" New Type (Two-Wheeler/Car/SUV) [{veh[2]}]: ").strip() or veh[2]
            new_model = input(f" New Model [{veh[3]}]: ").strip() or veh[3]

            cursor.execute(
                "UPDATE vehicles SET vehicle_type = %s, vehicle_model = %s WHERE vehicle_id = %s;",
                (new_type, new_model, veh[0])
            )
            conn.commit()
            print(" [✓] Vehicle details updated successfully!")
        else:
            print(" [✗] Invalid choice.")

    except Error as e:
        conn.rollback()
        print(f" [✗] Update failed: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 5: REMOVE ELIGIBLE VEHICLE RECORD
# ==============================================================================

def remove_vehicle():
    """
    Safely removes a vehicle record if it is not currently parked and does not
    violate relational database constraints.
    """
    print_banner("Option 5: Remove Eligible Vehicle Record")
    conn = get_connection()
    if not conn:
        return

    veh_num = input(" Enter Vehicle Number to remove: ").strip().upper()
    cursor = conn.cursor()
    try:
        # Check if vehicle exists
        cursor.execute("SELECT vehicle_id FROM vehicles WHERE vehicle_number = %s;", (veh_num,))
        veh = cursor.fetchone()
        if not veh:
            print(" [✗] Vehicle not found.")
            return
        vehicle_id = veh[0]

        # Check for active parking record
        cursor.execute("SELECT record_id FROM parking_records WHERE vehicle_id = %s AND parking_status = 'Active';", (vehicle_id,))
        active_rec = cursor.fetchone()
        if active_rec:
            print(" [!] Cannot remove vehicle: It is CURRENTLY PARKED in the parking lot.")
            print(" [!] Please record vehicle exit and complete payment first.")
            return

        # Check for completed historical records
        cursor.execute("SELECT COUNT(*) FROM parking_records WHERE vehicle_id = %s;", (vehicle_id,))
        hist_count = cursor.fetchone()[0]

        if hist_count > 0:
            print(f" [!] This vehicle has {hist_count} historical parking session(s).")
            print(" [!] Due to database referential integrity, historical audit records cannot be orphaned.")
            confirm = input(" Are you sure you want to attempt deletion? (Y/N): ").strip().upper()
            if confirm != 'Y':
                print(" [i] Deletion cancelled by user.")
                return

        confirm = input(f" Are you sure you want to delete vehicle {veh_num}? (Y/N): ").strip().upper()
        if confirm == 'Y':
            cursor.execute("DELETE FROM vehicles WHERE vehicle_id = %s;", (vehicle_id,))
            conn.commit()
            print(f" [✓] Vehicle {veh_num} removed successfully.")
        else:
            print(" [i] Operation cancelled.")

    except Error as e:
        conn.rollback()
        if e.errno == 1451:  # Foreign key constraint fails
            print(" [✗] Cannot delete vehicle: Historical parking or payment records reference this vehicle.")
            print(" [i] Preserving audit trails ensures financial and log integrity.")
        else:
            print(f" [✗] Error removing vehicle: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 6: VIEW ALL PARKING SLOTS
# ==============================================================================

def view_all_parking_slots():
    """Displays all parking slots, their categorized types, and availability status."""
    print_banner("Option 6: View All Parking Slots")
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    try:
        cursor.execute("SELECT slot_id, slot_number, slot_type, slot_status FROM parking_slots ORDER BY slot_id ASC;")
        slots = cursor.fetchall()
        headers = ["Slot ID", "Slot Number", "Slot Type", "Availability Status"]
        print_table(headers, slots)

        # Slot Statistics Summary
        cursor.execute("""
            SELECT 
                COUNT(*) AS total,
                SUM(CASE WHEN slot_status = 'Available' THEN 1 ELSE 0 END) AS available,
                SUM(CASE WHEN slot_status = 'Occupied' THEN 1 ELSE 0 END) AS occupied
            FROM parking_slots;
        """)
        stats = cursor.fetchone()
        print(f" Slot Summary: Total: {stats[0]} | Available: {stats[1] or 0} | Occupied: {stats[2] or 0}\n")
    except Error as e:
        print(f" [✗] Error retrieving slots: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 7: ADD NEW PARKING SLOT
# ==============================================================================

def add_parking_slot():
    """Adds a new parking slot to the database."""
    print_banner("Option 7: Add New Parking Slot")
    conn = get_connection()
    if not conn:
        return

    slot_number = input(" Enter New Slot Number (e.g., S-106 or T-206): ").strip().upper()
    if not slot_number:
        print(" [✗] Slot number cannot be empty.")
        return

    print(" Select Slot Type:")
    print("  1. Four-Wheeler (Car / SUV)")
    print("  2. Two-Wheeler (Bike / Scooter)")
    choice = input(" Enter choice (1/2): ").strip()

    if choice == '1':
        slot_type = "Four-Wheeler"
    elif choice == '2':
        slot_type = "Two-Wheeler"
    else:
        print(" [✗] Invalid slot type.")
        return

    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO parking_slots (slot_number, slot_type, slot_status) VALUES (%s, %s, 'Available');",
            (slot_number, slot_type)
        )
        conn.commit()
        print(f" [✓] Parking Slot '{slot_number}' ({slot_type}) added successfully!")
    except Error as e:
        conn.rollback()
        if e.errno == 1062:  # Duplicate entry
            print(f" [✗] Error: Slot '{slot_number}' already exists in the system.")
        else:
            print(f" [✗] Error adding slot: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 8: UPDATE PARKING SLOT DETAILS
# ==============================================================================

def update_parking_slot():
    """Modifies the details or type of an existing parking slot."""
    print_banner("Option 8: Update Parking Slot Details")
    conn = get_connection()
    if not conn:
        return

    slot_number = input(" Enter Slot Number to update (e.g., S-101): ").strip().upper()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT slot_id, slot_number, slot_type, slot_status FROM parking_slots WHERE slot_number = %s;", (slot_number,))
        slot = cursor.fetchone()
        if not slot:
            print(" [✗] Parking slot not found.")
            return

        slot_id, cur_num, cur_type, cur_status = slot
        print(f"\n Current Slot Info: Number={cur_num}, Type={cur_type}, Status={cur_status}")

        if cur_status == 'Occupied':
            print(" [!] Warning: This slot is currently OCCUPIED by a parked vehicle.")
            print(" [!] You cannot change slot type or force availability while a vehicle is parked.")
            return

        new_number = input(f" Enter New Slot Number [{cur_num}]: ").strip().upper() or cur_num
        print(" Select New Slot Type (Press Enter to keep current):")
        print("  1. Four-Wheeler")
        print("  2. Two-Wheeler")
        type_choice = input(f" Choice (Current: {cur_type}): ").strip()
        if type_choice == '1':
            new_type = "Four-Wheeler"
        elif type_choice == '2':
            new_type = "Two-Wheeler"
        else:
            new_type = cur_type

        cursor.execute(
            "UPDATE parking_slots SET slot_number = %s, slot_type = %s WHERE slot_id = %s;",
            (new_number, new_type, slot_id)
        )
        conn.commit()
        print(f" [✓] Parking Slot '{cur_num}' updated successfully to '{new_number}' ({new_type})!")
    except Error as e:
        conn.rollback()
        print(f" [✗] Error updating slot: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 9: DELETE ELIGIBLE PARKING SLOT
# ==============================================================================

def delete_parking_slot():
    """
    Safely deletes a parking slot only if it is not currently occupied and
    not referenced by historical parking records.
    """
    print_banner("Option 9: Delete Eligible Parking Slot")
    conn = get_connection()
    if not conn:
        return

    slot_number = input(" Enter Slot Number to delete: ").strip().upper()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT slot_id, slot_status FROM parking_slots WHERE slot_number = %s;", (slot_number,))
        slot = cursor.fetchone()
        if not slot:
            print(" [✗] Parking slot not found.")
            return

        slot_id, slot_status = slot
        if slot_status == 'Occupied':
            print(" [✗] Cannot delete: Slot is currently OCCUPIED by a vehicle.")
            return

        # Check for historical references in parking_records
        cursor.execute("SELECT COUNT(*) FROM parking_records WHERE slot_id = %s;", (slot_id,))
        ref_count = cursor.fetchone()[0]
        if ref_count > 0:
            print(f" [✗] Cannot delete slot '{slot_number}': It has {ref_count} historical parking record(s).")
            print(" [i] Deleting referenced slots would break past audit trails and reports.")
            return

        confirm = input(f" Are you sure you want to permanently delete slot '{slot_number}'? (Y/N): ").strip().upper()
        if confirm == 'Y':
            cursor.execute("DELETE FROM parking_slots WHERE slot_id = %s;", (slot_id,))
            conn.commit()
            print(f" [✓] Parking slot '{slot_number}' deleted successfully.")
        else:
            print(" [i] Operation cancelled.")

    except Error as e:
        conn.rollback()
        print(f" [✗] Error deleting slot: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 10: ASSIGN PARKING SLOT (MANUAL / RE-ASSIGNMENT)
# ==============================================================================

def assign_parking_slot():
    """
    Assigns an available parking slot to a registered vehicle that is not
    currently parked, or facilitates slot relocation.
    """
    print_banner("Option 10: Assign Parking Slot")
    conn = get_connection()
    if not conn:
        return

    veh_num = input(" Enter Registered Vehicle Number: ").strip().upper()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT vehicle_id, vehicle_type FROM vehicles WHERE vehicle_number = %s;", (veh_num,))
        veh = cursor.fetchone()
        if not veh:
            print(f" [✗] Vehicle '{veh_num}' is not registered. Please register it using Option 2.")
            return

        vehicle_id, veh_type = veh

        # Check if already has active parking record
        cursor.execute("SELECT record_id, slot_id FROM parking_records WHERE vehicle_id = %s AND parking_status = 'Active';", (vehicle_id,))
        active_rec = cursor.fetchone()
        if active_rec:
            print(f" [!] Vehicle '{veh_num}' is already parked in Slot ID {active_rec[1]}.")
            reassign = input(" Do you want to reassign to a new slot? (Y/N): ").strip().upper()
            if reassign != 'Y':
                return
            old_slot_id = active_rec[1]
            old_record_id = active_rec[0]
        else:
            old_slot_id = None
            old_record_id = None

        # Determine required slot type
        required_type = "Two-Wheeler" if veh_type == "Two-Wheeler" else "Four-Wheeler"

        # Show available slots
        cursor.execute(
            "SELECT slot_id, slot_number FROM parking_slots WHERE slot_type = %s AND slot_status = 'Available' ORDER BY slot_id ASC;",
            (required_type,)
        )
        avail = cursor.fetchall()
        if not avail:
            print(f" [✗] No available {required_type} slots at this time.")
            return

        print(f"\n Available {required_type} Slots:")
        for s in avail:
            print(f"  Slot ID: {s[0]} -> Slot Number: {s[1]}")

        target_slot_num = input(" Enter Slot Number to assign: ").strip().upper()
        target_slot = None
        for s in avail:
            if s[1].upper() == target_slot_num:
                target_slot = s
                break

        if not target_slot:
            print(" [✗] Invalid or unavailable slot selected.")
            return

        new_slot_id = target_slot[0]
        now_dt = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if old_record_id:
            # Free old slot and update existing record
            cursor.execute("UPDATE parking_slots SET slot_status = 'Available' WHERE slot_id = %s;", (old_slot_id,))
            cursor.execute("UPDATE parking_records SET slot_id = %s WHERE record_id = %s;", (new_slot_id, old_record_id))
        else:
            # Insert new active record
            cursor.execute(
                "INSERT INTO parking_records (vehicle_id, slot_id, entry_time, parking_fee, parking_status) VALUES (%s, %s, %s, 0.00, 'Active');",
                (vehicle_id, new_slot_id, now_dt)
            )
            cursor.execute("UPDATE vehicles SET entry_time = %s, exit_time = NULL WHERE vehicle_id = %s;", (now_dt, vehicle_id))

        # Mark new slot occupied
        cursor.execute("UPDATE parking_slots SET slot_status = 'Occupied' WHERE slot_id = %s;", (new_slot_id,))
        conn.commit()

        print(f" [✓] Success: Vehicle '{veh_num}' successfully assigned to Slot '{target_slot[1]}'!")

    except Error as e:
        conn.rollback()
        print(f" [✗] Error assigning slot: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 11: RECORD VEHICLE EXIT
# ==============================================================================

def record_vehicle_exit():
    """
    Handles vehicle exit workflow:
    1. Validates active parking record.
    2. Calculates duration in exact hours and rounds up for billing.
    3. Calculates parking fee based on vehicle category.
    4. Completes parking record, updates slot to Available, and records exit time.
    5. Offers immediate option to process payment.
    """
    print_banner("Option 11: Record Vehicle Exit")
    conn = get_connection()
    if not conn:
        return

    veh_num = input(" Enter Vehicle Number exiting: ").strip().upper()
    cursor = conn.cursor()
    try:
        # Fetch active parking session
        query = """
            SELECT 
                pr.record_id,
                pr.vehicle_id,
                pr.slot_id,
                pr.entry_time,
                ps.slot_number,
                ps.slot_type,
                v.vehicle_type,
                v.vehicle_model,
                c.customer_name
            FROM parking_records pr
            JOIN vehicles v ON pr.vehicle_id = v.vehicle_id
            JOIN customers c ON v.customer_id = c.customer_id
            JOIN parking_slots ps ON pr.slot_id = ps.slot_id
            WHERE v.vehicle_number = %s AND pr.parking_status = 'Active';
        """
        cursor.execute(query, (veh_num,))
        active_session = cursor.fetchone()

        if not active_session:
            print(f" [✗] No active parking session found for vehicle '{veh_num}'.")
            return

        (record_id, vehicle_id, slot_id, entry_time,
         slot_number, slot_type, veh_type, veh_model, cust_name) = active_session

        exit_time = datetime.now()
        # Calculate Duration
        if isinstance(entry_time, str):
            entry_dt = datetime.strptime(entry_time, '%Y-%m-%d %H:%M:%S')
        else:
            entry_dt = entry_time

        duration_delta = exit_time - entry_dt
        duration_seconds = max(0, duration_delta.total_seconds())
        duration_hours_exact = duration_seconds / 3600.0

        # Billing Rule:
        # Minimum charge is 1 hour; partial hours rounded UP to next integer hour.
        billed_hours = math.ceil(duration_hours_exact)
        if billed_hours <= 0:
            billed_hours = 1

        # Rate determination
        rate_per_hour = RATE_TWO_WHEELER if slot_type == "Two-Wheeler" else RATE_FOUR_WHEELER
        total_fee = round(billed_hours * rate_per_hour, 2)

        exit_time_str = exit_time.strftime('%Y-%m-%d %H:%M:%S')

        # Execute exit transaction

        # Update parking record
        cursor.execute(
            """UPDATE parking_records 
               SET exit_time = %s, duration_hours = %s, parking_fee = %s, parking_status = 'Completed' 
               WHERE record_id = %s;""",
            (exit_time_str, round(duration_hours_exact, 2), total_fee, record_id)
        )

        # Update vehicle table exit time
        cursor.execute("UPDATE vehicles SET exit_time = %s WHERE vehicle_id = %s;", (exit_time_str, vehicle_id))

        # Free the parking slot
        cursor.execute("UPDATE parking_slots SET slot_status = 'Available' WHERE slot_id = %s;", (slot_id,))

        conn.commit()

        # Display Exit & Fee Receipt
        print("\n" + "=" * 55)
        print("             VEHICLE EXIT BILL / RECEIPT")
        print("=" * 55)
        print(f" Record ID         : {record_id}")
        print(f" Customer Name     : {cust_name}")
        print(f" Vehicle Number    : {veh_num} ({veh_type} - {veh_model})")
        print(f" Parking Slot      : {slot_number} ({slot_type})")
        print(f" Entry Time        : {entry_dt.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f" Exit Time         : {exit_time_str}")
        print(f" Elapsed Time      : {int(duration_seconds // 3600)} hr {int((duration_seconds % 3600) // 60)} min")
        print(f" Billed Duration   : {billed_hours} hour(s) [Rule: Ceil rounding, min 1 hr]")
        print(f" Hourly Rate       : Rs. {rate_per_hour:.2f} / hr")
        print("-" * 55)
        print(f" TOTAL PARKING FEE : Rs. {total_fee:.2f}")
        print("=" * 55)
        print(" [✓] Exit recorded successfully! Parking slot is now marked AVAILABLE.\n")

        # Prompt for immediate payment
        pay_now = input(" Would you like to record payment now? (Y/N): ").strip().upper()
        if pay_now == 'Y':
            process_payment_flow(record_id, total_fee, veh_num, cust_name)

    except Error as e:
        conn.rollback()
        print(f" [✗] Error processing vehicle exit: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 12: CALCULATE AND RECORD PARKING FEE / PAYMENT
# ==============================================================================

def process_payment_flow(record_id, amount, veh_num, cust_name):
    """Internal helper to record payment for a given record."""
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    try:
        # Check if payment already exists
        cursor.execute("SELECT payment_id, payment_method, payment_status FROM payments WHERE record_id = %s;", (record_id,))
        existing_pay = cursor.fetchone()
        if existing_pay:
            print(f" [!] Record #{record_id} already has a payment registered (Payment ID #{existing_pay[0]}, Status: {existing_pay[2]}).")
            return

        print(f"\n Payment Collection for Record #{record_id} (Vehicle: {veh_num}, Owner: {cust_name})")
        print(f" Amount Due: Rs. {amount:.2f}")
        print(" Select Payment Method:")
        print("  1. Cash")
        print("  2. UPI (GPay / PhonePe / Paytm)")
        print("  3. Credit / Debit Card")
        method_choice = input(" Enter choice (1/2/3): ").strip()

        if method_choice == '1':
            method = "Cash"
        elif method_choice == '2':
            method = "UPI"
        elif method_choice == '3':
            method = "Card"
        else:
            print(" [✗] Invalid payment method selected.")
            return

        # Academic simulation prompt
        print(f"\n [Simulation] Processing {method} payment of Rs. {amount:.2f}...")
        now_dt = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        cursor.execute(
            """INSERT INTO payments (record_id, payment_date, amount, payment_method, payment_status)
               VALUES (%s, %s, %s, %s, 'Successful');""",
            (record_id, now_dt, amount, method)
        )
        conn.commit()
        payment_id = cursor.lastrowid

        print("\n" + "*" * 50)
        print("             PAYMENT SUCCESS RECEIPT")
        print("*" * 50)
        print(f" Payment ID       : {payment_id}")
        print(f" Record ID        : {record_id}")
        print(f" Vehicle Number   : {veh_num}")
        print(f" Customer Name    : {cust_name}")
        print(f" Amount Paid      : Rs. {amount:.2f}")
        print(f" Payment Method   : {method}")
        print(f" Payment Status   : Successful")
        print(f" Date & Time      : {now_dt}")
        print("*" * 50)
        print(" [✓] Payment recorded and verified successfully in database!\n")

    except Error as e:
        conn.rollback()
        print(f" [✗] Error processing payment: {e}")
    finally:
        cursor.close()
        conn.close()


def calculate_and_record_payment():
    """
    Menu Option 12: Displays unpaid completed parking records and records payment.
    """
    print_banner("Option 12: Calculate and Record Parking Fee")
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    try:
        # Find completed sessions that have NO successful payment
        query = """
            SELECT 
                pr.record_id,
                v.vehicle_number,
                c.customer_name,
                pr.duration_hours,
                pr.parking_fee,
                DATE_FORMAT(pr.exit_time, '%Y-%m-%d %H:%i') AS exit_dt
            FROM parking_records pr
            JOIN vehicles v ON pr.vehicle_id = v.vehicle_id
            JOIN customers c ON v.customer_id = c.customer_id
            LEFT JOIN payments p ON pr.record_id = p.record_id
            WHERE pr.parking_status = 'Completed' AND (p.payment_id IS NULL OR p.payment_status != 'Successful')
            ORDER BY pr.record_id DESC;
        """
        cursor.execute(query)
        unpaid = cursor.fetchall()

        if not unpaid:
            print(" [✓] Great! There are no pending/unpaid parking fees.")
            return

        headers = ["Record ID", "Vehicle No", "Customer", "Duration (hrs)", "Fee (Rs.)", "Exit Time"]
        print("\n Pending Payments:")
        print_table(headers, unpaid)

        rec_input = input(" Enter Record ID to process payment: ").strip()
        if not rec_input.isdigit():
            print(" [✗] Invalid Record ID.")
            return

        rec_id = int(rec_input)
        selected_rec = None
        for u in unpaid:
            if u[0] == rec_id:
                selected_rec = u
                break

        if not selected_rec:
            print(" [✗] Record ID not found in pending list.")
            return

        process_payment_flow(rec_id, float(selected_rec[4]), selected_rec[1], selected_rec[2])

    except Error as e:
        print(f" [✗] Error retrieving pending payments: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 13: VIEW PARKING HISTORY
# ==============================================================================

def view_parking_history():
    """Displays comprehensive historical parking records with filtering options."""
    print_banner("Option 13: View Parking History")
    conn = get_connection()
    if not conn:
        return

    print(" Filter Options:")
    print("  1. View All Historical Records")
    print("  2. Filter by Vehicle Number")
    filter_choice = input(" Enter choice (1/2): ").strip()

    cursor = conn.cursor()
    try:
        base_query = """
            SELECT 
                pr.record_id,
                v.vehicle_number,
                c.customer_name,
                ps.slot_number,
                DATE_FORMAT(pr.entry_time, '%Y-%m-%d %H:%i') AS entry_dt,
                IFNULL(DATE_FORMAT(pr.exit_time, '%Y-%m-%d %H:%i'), 'Active') AS exit_dt,
                IFNULL(pr.duration_hours, '-') AS dur,
                pr.parking_fee,
                pr.parking_status,
                IFNULL(p.payment_status, 'Unpaid') AS payment_stat
            FROM parking_records pr
            JOIN vehicles v ON pr.vehicle_id = v.vehicle_id
            JOIN customers c ON v.customer_id = c.customer_id
            JOIN parking_slots ps ON pr.slot_id = ps.slot_id
            LEFT JOIN payments p ON pr.record_id = p.record_id
        """

        if filter_choice == '2':
            v_num = input(" Enter Vehicle Number: ").strip().upper()
            query = base_query + " WHERE v.vehicle_number LIKE %s ORDER BY pr.record_id DESC;"
            cursor.execute(query, (f"%{v_num}%",))
        else:
            query = base_query + " ORDER BY pr.record_id DESC;"
            cursor.execute(query)

        rows = cursor.fetchall()
        headers = ["Rec ID", "Vehicle No", "Customer", "Slot", "Entry Time", "Exit Time", "Duration (h)", "Fee (Rs)", "Status", "Payment"]
        print_table(headers, rows)

    except Error as e:
        print(f" [✗] Error retrieving parking history: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 14: VIEW PAYMENTS AND PARKING STATISTICS
# ==============================================================================

def view_payments_and_statistics():
    """
    Calculates and displays real-time parking statistics, slot utilization,
    and payment history from the database using SQL aggregate functions.
    """
    print_banner("Option 14: Payments & Parking Statistics Dashboard")
    conn = get_connection()
    if not conn:
        return

    cursor = conn.cursor()
    try:
        # Part A: Aggregated Metrics
        metrics_query = """
            SELECT
                (SELECT COUNT(*) FROM customers) AS total_customers,
                (SELECT COUNT(*) FROM vehicles) AS total_vehicles,
                (SELECT COUNT(*) FROM parking_slots) AS total_slots,
                (SELECT COUNT(*) FROM parking_slots WHERE slot_status = 'Available') AS available_slots,
                (SELECT COUNT(*) FROM parking_slots WHERE slot_status = 'Occupied') AS occupied_slots,
                (SELECT COUNT(*) FROM parking_records WHERE parking_status = 'Active') AS active_sessions,
                (SELECT COUNT(*) FROM parking_records WHERE parking_status = 'Completed') AS completed_sessions,
                (SELECT COUNT(*) FROM payments WHERE payment_status = 'Successful') AS total_payments,
                (SELECT IFNULL(SUM(amount), 0.00) FROM payments WHERE payment_status = 'Successful') AS total_revenue,
                (SELECT IFNULL(SUM(parking_fee), 0.00) FROM parking_records WHERE parking_status = 'Completed' 
                 AND record_id NOT IN (SELECT record_id FROM payments WHERE payment_status = 'Successful')) AS unpaid_fees;
        """
        cursor.execute(metrics_query)
        stats = cursor.fetchone()

        (tot_cust, tot_veh, tot_slots, avail_slots, occ_slots,
         act_sess, comp_sess, tot_trans, tot_rev, unpaid_fees) = stats

        print("\n" + "=" * 60)
        print("          CAR PARKING SYSTEM ANALYTICS DASHBOARD")
        print("=" * 60)
        print(f"  Total Registered Customers    : {tot_cust}")
        print(f"  Total Registered Vehicles     : {tot_veh}")
        print(f"  Total Parking Slots           : {tot_slots}")
        print(f"    - Available Slots           : {avail_slots}")
        print(f"    - Occupied Slots            : {occ_slots}")
        print(f"  Currently Parked Vehicles     : {act_sess}")
        print(f"  Completed Parking Sessions    : {comp_sess}")
        print(f"  Total Payment Transactions    : {tot_trans}")
        print(f"  Total Collected Revenue       : Rs. {tot_rev:.2f}")
        print(f"  Total Outstanding Unpaid Fees : Rs. {unpaid_fees:.2f}")
        print("=" * 60)

        # Part B: Revenue by Payment Method
        cursor.execute("""
            SELECT payment_method, COUNT(*) AS txn_count, IFNULL(SUM(amount), 0.00) AS total_amt
            FROM payments
            WHERE payment_status = 'Successful'
            GROUP BY payment_method;
        """)
        method_stats = cursor.fetchall()
        if method_stats:
            print("\n Revenue by Payment Method:")
            print_table(["Payment Method", "Transactions", "Amount (Rs.)"], method_stats)

        # Part C: View Recent Payment Transactions
        view_txns = input(" Would you like to view detailed payment transactions? (Y/N): ").strip().upper()
        if view_txns == 'Y':
            pay_query = """
                SELECT 
                    p.payment_id,
                    p.record_id,
                    v.vehicle_number,
                    c.customer_name,
                    p.amount,
                    p.payment_method,
                    DATE_FORMAT(p.payment_date, '%Y-%m-%d %H:%i') AS pay_dt,
                    p.payment_status
                FROM payments p
                JOIN parking_records pr ON p.record_id = pr.record_id
                JOIN vehicles v ON pr.vehicle_id = v.vehicle_id
                JOIN customers c ON v.customer_id = c.customer_id
                ORDER BY p.payment_id DESC;
            """
            cursor.execute(pay_query)
            transactions = cursor.fetchall()
            headers = ["Pay ID", "Rec ID", "Vehicle No", "Customer", "Amount (Rs)", "Method", "Date & Time", "Status"]
            print_table(headers, transactions)

    except Error as e:
        print(f" [✗] Error retrieving statistics: {e}")
    finally:
        cursor.close()
        conn.close()


# ==============================================================================
# OPTION 15: APPLICATION EXIT & MAIN LOOP
# ==============================================================================

def display_menu():
    """Prints the exact 15-option console menu."""
    print("""
================================================
         CAR PARKING MANAGEMENT SYSTEM
================================================
1.  View All Vehicles
2.  Register Vehicle for Parking
3.  Search Vehicle
4.  Update Customer or Vehicle Details
5.  Remove Eligible Vehicle Record
6.  View All Parking Slots
7.  Add New Parking Slot
8.  Update Parking Slot Details
9.  Delete Eligible Parking Slot
10. Assign Parking Slot
11. Record Vehicle Exit
12. Calculate and Record Parking Fee
13. View Parking History
14. View Payments and Parking Statistics
15. Exit
================================================
""")


def main():
    """Main execution loop for Car Parking Management System."""
    print("\n" + "#" * 60)
    print(" Welcome to Car Parking Management System (Python + MySQL)")
    print(" BCA Mini-Project | Academic Edition")
    print("#" * 60)

    # Initial test connection
    conn = get_connection()
    if conn:
        print(" [✓] Database connected successfully.")
        conn.close()
    else:
        print(" [!] Please ensure MySQL is running and credentials in DB_CONFIG are set.")

    while True:
        display_menu()
        choice = input("Enter your choice: ").strip()

        if choice == '1':
            view_all_vehicles()
        elif choice == '2':
            register_vehicle()
            search_vehicle()
        elif choice == '4':
            update_customer_or_vehicle()
        elif choice == '5':
            remove_vehicle()
        elif choice == '6':
            view_all_parking_slots()
        elif choice == '7':
            add_parking_slot()
        elif choice == '8':
            update_parking_slot()
        elif choice == '9':
            delete_parking_slot()
        elif choice == '10':
            assign_parking_slot()
        elif choice == '11':
            record_vehicle_exit()
        elif choice == '12':
            calculate_and_record_payment()
        elif choice == '13':
            view_parking_history()
        elif choice == '14':
            view_payments_and_statistics()
        elif choice == '15':
            print("\n" + "=" * 60)
            print(" Thank you for using Car Parking Management System!")
            print(" Exiting application safely...")
            print("=" * 60 + "\n")
            sys.exit(0)
        else:
            print("\n [✗] Invalid choice! Please select a number between 1 and 15.")

        input("\n Press [Enter] to return to the Main Menu...")


if __name__ == "__main__":
    main()
