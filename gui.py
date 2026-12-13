"""
PARKFLOW — Smart Parking Operations
Tkinter GUI for the existing `car_parking` MySQL database.

Expected tables/columns are taken from the existing main_fixed.py:
customers(customer_id, customer_name, phone, email, address)
vehicles(vehicle_id, customer_id, vehicle_number, vehicle_type, vehicle_model, entry_time, exit_time)
parking_slots(slot_id, slot_number, slot_type, slot_status)
parking_records(record_id, vehicle_id, slot_id, entry_time, exit_time, duration_hours, parking_fee, parking_status)
payments(payment_id, record_id, payment_date, amount, payment_method, payment_status)

This file does not create or alter database tables.
"""
import os
import math
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime
from decimal import Decimal, InvalidOperation
import mysql.connector
from mysql.connector import Error

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "$am2007hithA4"),
    "database": os.getenv("MYSQL_DATABASE", "car_parking"),
}
RATE_TWO_WHEELER = Decimal("20.00")
RATE_FOUR_WHEELER = Decimal("50.00")

BG = "#202428"
PANEL = "#2B3036"
ELEVATED = "#343A40"
CYAN = "#20C4D8"
CYAN_DARK = "#1199AC"
TEXT = "#F4F6F8"
MUTED = "#A7B0B8"
BORDER = "#454C54"
GREEN = "#78C69A"
AMBER = "#E6B65C"
RED = "#E47777"
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI Semibold", 10)
FONT_TITLE = ("Segoe UI Semibold", 20)


class ParkFlowApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PARKFLOW — Smart Parking Operations")
        self.geometry("1400x850")
        self.minsize(1050, 680)
        self.configure(bg=BG)
        self.current_page = "Overview"
        self.page_frame = None
        self._style()
        self._layout()
        self.show_page("Overview")
        self.after(1200, self.update_clock)

    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(".", font=FONT, background=BG, foreground=TEXT)
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=TEXT, rowheight=30, bordercolor=BORDER,
                    borderwidth=0, font=FONT)
        s.configure("Treeview.Heading", background=ELEVATED, foreground=TEXT,
                    relief="flat", font=FONT_BOLD, padding=(8, 9))
        s.map("Treeview", background=[("selected", CYAN_DARK)],
              foreground=[("selected", TEXT)])
        s.configure("TCombobox", fieldbackground=ELEVATED, background=ELEVATED,
                    foreground=TEXT, arrowcolor=CYAN)
        s.configure("Vertical.TScrollbar", background=ELEVATED,
                    troughcolor=PANEL, arrowcolor=TEXT)
        s.configure("Horizontal.TScrollbar", background=ELEVATED,
                    troughcolor=PANEL, arrowcolor=TEXT)

    def _layout(self):
        header = tk.Frame(self, bg=BG, height=76)
        header.pack(fill="x", padx=22, pady=(16, 10))
        tk.Label(header, text="PARK", fg=TEXT, bg=BG,
                 font=("Segoe UI Semibold", 20)).pack(side="left")
        tk.Label(header, text="FLOW", fg=CYAN, bg=BG,
                 font=("Segoe UI Semibold", 20)).pack(side="left")
        tk.Label(header, text="SMART PARKING OPERATIONS", fg=MUTED, bg=BG,
                 font=("Segoe UI", 9)).pack(side="left", padx=(16, 0), pady=(10, 0))
        self.db_status = tk.Label(header, text="● Checking database", fg=AMBER,
                                  bg=BG, font=FONT_BOLD)
        self.db_status.pack(side="right", padx=(18, 0))
        self.clock = tk.Label(header, text="", fg=MUTED, bg=BG, font=FONT)
        self.clock.pack(side="right", padx=14)
        self.refresh_button = self.make_button(header, "↻  Refresh", self.refresh_page,
                                               secondary=True)
        self.refresh_button.pack(side="right", padx=5)
        self.primary_button = self.make_button(header, "+  Register Vehicle",
                                               lambda: self.register_vehicle())
        self.primary_button.pack(side="right", padx=5)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=22, pady=(0, 20))
        nav = tk.Frame(body, bg=PANEL, width=190, highlightbackground=BORDER,
                       highlightthickness=1)
        nav.pack(side="left", fill="y", padx=(0, 16))
        nav.pack_propagate(False)
        tk.Label(nav, text="WORKSPACE", bg=PANEL, fg=MUTED,
                 font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=17, pady=(18, 12))
        self.nav_buttons = {}
        for name, icon in [
            ("Overview", "▦"), ("Vehicle Records", "▰"), ("Customer Management", "♙"),
            ("Parking Slots", "▤"), ("Parking Sessions", "◷"), ("Payments", "＄"),
            ("Payment Receipts", "▧"), ("Reports", "▥")
        ]:
            b = tk.Button(nav, text=f"{icon}   {name}", anchor="w",
                          command=lambda n=name: self.show_page(n),
                          bg=PANEL, fg=MUTED, activebackground=ELEVATED,
                          activeforeground=TEXT, relief="flat", bd=0,
                          padx=16, pady=12, font=FONT, cursor="hand2")
            b.pack(fill="x", padx=7, pady=2)
            self.nav_buttons[name] = b
        tk.Frame(nav, bg=BORDER, height=1).pack(fill="x", padx=14, pady=15)
        tk.Label(nav, text="DATABASE", bg=PANEL, fg=MUTED,
                 font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=17)
        tk.Label(nav, text="car_parking", bg=PANEL, fg=TEXT,
                 font=FONT_BOLD).pack(anchor="w", padx=17, pady=(6, 2))
        tk.Label(nav, text="Python  •  MySQL", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=17)

        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)

    def make_button(self, parent, text, command, secondary=False, danger=False):
        bg = RED if danger else (ELEVATED if secondary else CYAN_DARK)
        fg = TEXT if secondary or danger else "#101719"
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                         activebackground=CYAN if not danger else RED,
                         activeforeground=TEXT, relief="flat", bd=0,
                         padx=14, pady=8, font=FONT_BOLD, cursor="hand2")

    def update_clock(self):
        self.clock.config(text=datetime.now().strftime("%a, %d %b %Y  •  %I:%M:%S %p"))
        self.after(1000, self.update_clock)

    def db(self):
        """Open a fresh connection; never asks for a password via terminal input."""
        return mysql.connector.connect(**DB_CONFIG)

    def query(self, sql, params=(), fetch="all", commit=False):
        conn = None
        cur = None
        try:
            conn = self.db()
            cur = conn.cursor()
            cur.execute(sql, params)
            result = cur.fetchall() if fetch == "all" else (
                cur.fetchone() if fetch == "one" else cur.lastrowid)
            if commit:
                conn.commit()
            return result
        except Error:
            if conn:
                conn.rollback()
            raise
        finally:
            if cur:
                cur.close()
            if conn and conn.is_connected():
                conn.close()

    def test_connection(self):
        try:
            conn = self.db()
            conn.close()
            self.db_status.config(text="● Database connected", fg=GREEN)
            return True
        except Error as e:
            self.db_status.config(text="● Database unavailable", fg=RED)
            messagebox.showerror(
                "Database connection failed",
                f"Could not connect to MySQL database '{DB_CONFIG['database']}'.\n\n{e}\n\n"
                "Set MYSQL_PASSWORD (and optionally MYSQL_HOST / MYSQL_USER) in your environment."
            )
            return False

    def clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def page_heading(self, title, subtitle=""):
        top = tk.Frame(self.content, bg=BG)
        top.pack(fill="x", pady=(0, 16))
        tk.Label(top, text=title, bg=BG, fg=TEXT, font=FONT_TITLE).pack(anchor="w")
        if subtitle:
            tk.Label(top, text=subtitle, bg=BG, fg=MUTED, font=FONT).pack(anchor="w", pady=(4, 0))

    def show_page(self, name):
        self.current_page = name
        for n, b in self.nav_buttons.items():
            b.configure(bg=ELEVATED if n == name else PANEL,
                        fg=CYAN if n == name else MUTED)
        self.primary_button.configure(
            text="+  Register Vehicle" if name in ("Overview", "Vehicle Records") else
                 "+  Add Customer" if name == "Customer Management" else
                 "+  Record Payment" if name == "Payments" else "↻  Update",
            command=(self.register_vehicle if name in ("Overview", "Vehicle Records") else
                     self.add_customer if name == "Customer Management" else
                     self.record_payment if name == "Payments" else self.refresh_page))
        self.clear_content()
        try:
            if name == "Overview":
                self.page_overview()
            elif name == "Vehicle Records":
                self.page_vehicles()
            elif name == "Customer Management":
                self.page_customers()
            elif name == "Parking Slots":
                self.page_slots()
            elif name == "Parking Sessions":
                self.page_sessions()
            elif name == "Payments":
                self.page_payments()
            elif name == "Payment Receipts":
                self.page_receipts()
            elif name == "Reports":
                self.page_reports()
            self.test_connection_silent()
        except Error as e:
            self.db_status.config(text="● Database error", fg=RED)
            self.page_heading(name, "Database query failed")
            tk.Label(self.content, text=str(e), bg=PANEL, fg=RED, wraplength=800,
                     justify="left", padx=18, pady=18).pack(fill="x")
            self.make_button(self.content, "Retry", self.refresh_page).pack(anchor="w", pady=12)

    def test_connection_silent(self):
        try:
            c = self.db()
            c.close()
            self.db_status.config(text="● Database connected", fg=GREEN)
        except Error:
            self.db_status.config(text="● Database unavailable", fg=RED)

    def refresh_page(self):
        self.show_page(self.current_page)

    def panel(self, parent, title=None):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        if title:
            tk.Label(f, text=title, bg=PANEL, fg=TEXT, font=FONT_BOLD).pack(
                anchor="w", padx=14, pady=(12, 8))
        return f

    def stat_card(self, parent, label, value, note="", accent=CYAN):
        card = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        tk.Frame(card, bg=accent, width=4).pack(side="left", fill="y")
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(side="left", fill="both", expand=True, padx=14, pady=13)
        tk.Label(inner, text=label.upper(), bg=PANEL, fg=MUTED,
                 font=("Segoe UI Semibold", 8)).pack(anchor="w")
        tk.Label(inner, text=str(value), bg=PANEL, fg=TEXT,
                 font=("Segoe UI Semibold", 21)).pack(anchor="w", pady=(4, 0))
        if note:
            tk.Label(inner, text=note, bg=PANEL, fg=accent, font=("Segoe UI", 9)).pack(anchor="w")
        return card

    def make_tree(self, parent, columns, headings=None, height=10):
        wrap = tk.Frame(parent, bg=PANEL)
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height)
        for i, col in enumerate(columns):
            tree.heading(col, text=(headings[i] if headings else col.replace("_", " ").title()))
            tree.column(col, width=130, minwidth=80, anchor="w", stretch=True)
        vs = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hs = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        return tree

    def fill_tree(self, tree, rows):
        tree.delete(*tree.get_children())
        for row in rows:
            tree.insert("", "end", values=tuple("-" if v is None else v for v in row))

    def page_overview(self):
        self.page_heading("Operations overview", "Live snapshot of vehicles, occupancy and payment activity.")
        stats = self.query("""
            SELECT
              (SELECT COUNT(*) FROM vehicles),
              (SELECT COUNT(*) FROM customers),
              (SELECT COUNT(*) FROM parking_records WHERE parking_status='Active'),
              (SELECT COUNT(*) FROM parking_slots WHERE slot_status='Available'),
              (SELECT COUNT(*) FROM parking_records WHERE parking_status='Completed'),
              (SELECT COUNT(*) FROM payments WHERE payment_status='Successful'),
              (SELECT IFNULL(SUM(amount),0) FROM payments WHERE payment_status='Successful'),
              (SELECT IFNULL(SUM(pr.parking_fee),0) FROM parking_records pr
               WHERE pr.parking_status='Completed'
               AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.record_id=pr.record_id
                               AND p.payment_status='Successful'))
        """, fetch="one")
        cards = tk.Frame(self.content, bg=BG)
        cards.pack(fill="x")
        labels = [
            ("Registered vehicles", stats[0], "All vehicle records", CYAN),
            ("Customers", stats[1], "Registered customers", CYAN_DARK),
            ("Currently parked", stats[2], "Active parking sessions", AMBER),
            ("Available slots", stats[3], "Ready for allocation", GREEN),
            ("Completed sessions", stats[4], "Recorded exits", CYAN),
            ("Successful payments", stats[5], "Payment transactions", GREEN),
            ("Revenue collected", f"₹{Decimal(str(stats[6])):,.2f}", "Successful payments only", GREEN),
            ("Unpaid parking fees", f"₹{Decimal(str(stats[7])):,.2f}", "Completed sessions without successful payment", AMBER),
        ]
        for i, (label, value, note, accent) in enumerate(labels):
            c = self.stat_card(cards, label, value, note, accent)
            c.grid(row=i//4, column=i%4, sticky="nsew", padx=(0, 10), pady=(0, 10))
            cards.grid_columnconfigure(i%4, weight=1, uniform="stats")
        lower = tk.Frame(self.content, bg=BG)
        lower.pack(fill="both", expand=True, pady=(4, 0))
        left = self.panel(lower, "Currently parked vehicles")
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        t1 = self.make_tree(left, ("vehicle", "customer", "slot", "entry"), 
                            ("Vehicle", "Customer", "Slot", "Entry time"), 8)
        rows = self.query("""
            SELECT v.vehicle_number,c.customer_name,ps.slot_number,
                   DATE_FORMAT(pr.entry_time,'%d %b %Y %H:%i')
            FROM parking_records pr JOIN vehicles v ON v.vehicle_id=pr.vehicle_id
            JOIN customers c ON c.customer_id=v.customer_id
            JOIN parking_slots ps ON ps.slot_id=pr.slot_id
            WHERE pr.parking_status='Active' ORDER BY pr.entry_time DESC LIMIT 100
        """)
        self.fill_tree(t1, rows)
        right = self.panel(lower, "Recent payments")
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        t2 = self.make_tree(right, ("id", "vehicle", "amount", "method", "date"),
                            ("Payment ID", "Vehicle", "Amount", "Method", "Date"), 8)
        pay = self.query("""
            SELECT p.payment_id,v.vehicle_number,p.amount,p.payment_method,
                   DATE_FORMAT(p.payment_date,'%d %b %Y %H:%i')
            FROM payments p JOIN parking_records pr ON pr.record_id=p.record_id
            JOIN vehicles v ON v.vehicle_id=pr.vehicle_id
            ORDER BY p.payment_id DESC LIMIT 100
        """)
        self.fill_tree(t2, pay)

    def search_bar(self, parent, placeholder="Search records..."):
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ent = tk.Entry(bar, bg=ELEVATED, fg=TEXT, insertbackground=TEXT,
                       relief="flat", font=FONT)
        ent.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        ent.insert(0, placeholder)
        return bar, ent

    def page_vehicles(self):
        self.page_heading("Vehicle records", "Search registered vehicles and review their parking status.")
        bar, search = self.search_bar(self.content, "Search by registration, ID, customer or phone...")
        self.make_button(bar, "Search", lambda: load()).pack(side="left", padx=4)
        self.make_button(bar, "Clear", lambda: (search.delete(0, "end"), load()), secondary=True).pack(side="left")
        box = self.panel(self.content)
        box.pack(fill="both", expand=True)
        tree = self.make_tree(box, ("id","number","type","model","customer","phone","entry","exit","status"),
            ("ID","Registration","Type","Model","Customer","Phone","Last entry","Last exit","Parking status"), 16)
        def load():
            term = search.get().strip()
            sql = """
              SELECT v.vehicle_id,v.vehicle_number,v.vehicle_type,v.vehicle_model,c.customer_name,c.phone,
                DATE_FORMAT(v.entry_time,'%Y-%m-%d %H:%i'),DATE_FORMAT(v.exit_time,'%Y-%m-%d %H:%i'),
                IF(EXISTS(SELECT 1 FROM parking_records pr WHERE pr.vehicle_id=v.vehicle_id AND pr.parking_status='Active'),'Parked','Not parked')
              FROM vehicles v JOIN customers c ON c.customer_id=v.customer_id
            """
            params = ()
            if term and not term.startswith("Search by"):
                sql += " WHERE CAST(v.vehicle_id AS CHAR) LIKE %s OR v.vehicle_number LIKE %s OR c.customer_name LIKE %s OR c.phone LIKE %s"
                params = tuple([f"%{term}%"]*4)
            sql += " ORDER BY v.vehicle_id DESC"
            self.fill_tree(tree, self.query(sql, params))
        self.make_button(bar, "+ Register", self.register_vehicle).pack(side="right", padx=4)
        self.make_button(bar, "Edit selected", lambda: self.edit_vehicle(tree), secondary=True).pack(side="right", padx=4)
        self.make_button(bar, "Delete eligible", lambda: self.delete_vehicle(tree), danger=True).pack(side="right", padx=4)
        tree.bind("<Double-1>", lambda _e: self.edit_vehicle(tree))
        load()

    def page_customers(self):
        self.page_heading("Customer management", "Customer directory linked to registered vehicles.")
        bar, search = self.search_bar(self.content, "Search by customer ID, name or phone...")
        self.make_button(bar, "Search", lambda: load()).pack(side="left", padx=4)
        box = self.panel(self.content)
        box.pack(fill="both", expand=True)
        tree = self.make_tree(box, ("id","name","phone","email","address","vehicles"),
                              ("Customer ID","Full name","Phone","Email","Address","Vehicles"), 16)
        def load():
            term = search.get().strip()
            sql = """SELECT c.customer_id,c.customer_name,c.phone,c.email,c.address,
                     (SELECT COUNT(*) FROM vehicles v WHERE v.customer_id=c.customer_id)
                     FROM customers c"""
            params = ()
            if term and not term.startswith("Search by"):
                sql += " WHERE CAST(c.customer_id AS CHAR) LIKE %s OR c.customer_name LIKE %s OR c.phone LIKE %s"
                params = (f"%{term}%",)*3
            sql += " ORDER BY c.customer_id DESC"
            self.fill_tree(tree, self.query(sql, params))
        self.make_button(bar, "+ Add customer", self.add_customer).pack(side="right", padx=4)
        self.make_button(bar, "Edit selected", lambda: self.edit_customer(tree), secondary=True).pack(side="right", padx=4)
        self.make_button(bar, "Delete eligible", lambda: self.delete_customer(tree), danger=True).pack(side="right", padx=4)
        load()

    def page_slots(self):
        self.page_heading("Parking slots", "Physical slot availability from the existing parking_slots table.")
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        box = self.panel(self.content)
        box.pack(fill="both", expand=True)
        tree = self.make_tree(box, ("id","number","type","status","vehicle","entry"),
                              ("Slot ID","Slot number","Slot type","Status","Assigned vehicle","Entry time"), 16)
        def load():
            rows = self.query("""
              SELECT ps.slot_id,ps.slot_number,ps.slot_type,ps.slot_status,
                IFNULL(v.vehicle_number,'-'),IFNULL(DATE_FORMAT(pr.entry_time,'%Y-%m-%d %H:%i'),'-')
              FROM parking_slots ps
              LEFT JOIN parking_records pr ON pr.slot_id=ps.slot_id AND pr.parking_status='Active'
              LEFT JOIN vehicles v ON v.vehicle_id=pr.vehicle_id ORDER BY ps.slot_id
            """)
            self.fill_tree(tree, rows)
        self.make_button(bar, "+ Add slot", self.add_slot).pack(side="left", padx=(0, 6))
        self.make_button(bar, "Edit selected", lambda: self.edit_slot(tree), secondary=True).pack(side="left", padx=6)
        self.make_button(bar, "Delete eligible", lambda: self.delete_slot(tree), danger=True).pack(side="left", padx=6)
        load()

    def page_sessions(self):
        self.page_heading("Parking sessions", "Track active parking, completed sessions and fee status.")
        bar, search = self.search_bar(self.content, "Search session ID, vehicle, customer or status...")
        self.make_button(bar, "Search", lambda: load()).pack(side="left", padx=4)
        box = self.panel(self.content)
        box.pack(fill="both", expand=True)
        tree = self.make_tree(box, ("id","vehicle","customer","slot","entry","exit","hours","fee","status","payment"),
            ("Session ID","Vehicle","Customer","Slot","Entry","Exit","Duration h","Fee ₹","Status","Payment"), 16)
        def load():
            term = search.get().strip()
            sql = """
              SELECT pr.record_id,v.vehicle_number,c.customer_name,ps.slot_number,
                DATE_FORMAT(pr.entry_time,'%Y-%m-%d %H:%i'),
                DATE_FORMAT(pr.exit_time,'%Y-%m-%d %H:%i'),pr.duration_hours,pr.parking_fee,pr.parking_status,
                IFNULL((SELECT p.payment_status FROM payments p WHERE p.record_id=pr.record_id ORDER BY p.payment_id DESC LIMIT 1),'Unpaid')
              FROM parking_records pr JOIN vehicles v ON v.vehicle_id=pr.vehicle_id
              JOIN customers c ON c.customer_id=v.customer_id JOIN parking_slots ps ON ps.slot_id=pr.slot_id
            """
            params = ()
            if term and not term.startswith("Search session"):
                sql += " WHERE CAST(pr.record_id AS CHAR) LIKE %s OR v.vehicle_number LIKE %s OR c.customer_name LIKE %s OR pr.parking_status LIKE %s"
                params = (f"%{term}%",)*4
            sql += " ORDER BY pr.record_id DESC"
            self.fill_tree(tree, self.query(sql, params))
        self.make_button(bar, "Record entry", self.register_vehicle).pack(side="right", padx=4)
        self.make_button(bar, "Record exit", self.record_exit, secondary=True).pack(side="right", padx=4)
        load()

    def page_payments(self):
        self.page_heading("Payments", "Successful payment transactions stored in MySQL.")
        bar, search = self.search_bar(self.content, "Search payment ID, session ID, vehicle or method...")
        self.make_button(bar, "Search", lambda: load()).pack(side="left", padx=4)
        box = self.panel(self.content)
        box.pack(fill="both", expand=True)
        tree = self.make_tree(box, ("id","session","vehicle","customer","amount","method","date","status"),
            ("Payment ID","Session ID","Vehicle","Customer","Amount ₹","Method","Date","Status"), 16)
        def load():
            term = search.get().strip()
            sql = """SELECT p.payment_id,p.record_id,v.vehicle_number,c.customer_name,p.amount,p.payment_method,
                     DATE_FORMAT(p.payment_date,'%Y-%m-%d %H:%i'),p.payment_status
                     FROM payments p JOIN parking_records pr ON pr.record_id=p.record_id
                     JOIN vehicles v ON v.vehicle_id=pr.vehicle_id JOIN customers c ON c.customer_id=v.customer_id"""
            params = ()
            if term and not term.startswith("Search payment"):
                sql += " WHERE CAST(p.payment_id AS CHAR) LIKE %s OR CAST(p.record_id AS CHAR) LIKE %s OR v.vehicle_number LIKE %s OR p.payment_method LIKE %s"
                params = (f"%{term}%",)*4
            sql += " ORDER BY p.payment_id DESC"
            self.fill_tree(tree, self.query(sql, params))
        self.make_button(bar, "+ Record payment", self.record_payment).pack(side="right", padx=4)
        self.make_button(bar, "Receipt", lambda: self.receipt_for_selected(tree), secondary=True).pack(side="right", padx=4)
        load()

    def page_receipts(self):
        self.page_heading("Payment receipts", "Load a real payment record to preview and save a receipt.")
        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x", pady=(0, 12))
        tk.Label(row, text="Payment ID", bg=BG, fg=MUTED).pack(side="left", padx=(0, 8))
        self.receipt_id = tk.Entry(row, bg=ELEVATED, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.receipt_id.pack(side="left", ipady=8, padx=(0, 8))
        self.make_button(row, "Load receipt", self.load_receipt).pack(side="left")
        self.receipt_text = tk.Text(self.content, bg="#FFFFFF", fg="#202428", font=("Consolas", 11),
                                    wrap="word", relief="flat", padx=28, pady=24)
        self.receipt_text.pack(fill="both", expand=True)
        self.receipt_text.insert("1.0", "PARKFLOW\nSmart Parking Operations\n\nEnter an existing Payment ID and choose “Load receipt”.")
        bottom = tk.Frame(self.content, bg=BG)
        bottom.pack(fill="x", pady=(10, 0))
        self.make_button(bottom, "Save receipt as .txt", self.save_receipt, secondary=True).pack(side="left")

    def page_reports(self):
        self.page_heading("Reports", "Summary values and transaction listings calculated from actual database records.")
        stats = self.query("""
            SELECT (SELECT COUNT(*) FROM vehicles),(SELECT COUNT(*) FROM customers),
              (SELECT COUNT(*) FROM parking_records WHERE parking_status='Active'),
              (SELECT COUNT(*) FROM parking_records WHERE parking_status='Completed'),
              (SELECT IFNULL(SUM(amount),0) FROM payments WHERE payment_status='Successful'),
              (SELECT COUNT(*) FROM parking_records pr WHERE pr.parking_status='Completed'
                AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.record_id=pr.record_id AND p.payment_status='Successful'))
        """, fetch="one")
        grid = tk.Frame(self.content, bg=BG)
        grid.pack(fill="x")
        for i, (label, val, accent) in enumerate([
            ("Registered vehicles", stats[0], CYAN), ("Customers", stats[1], CYAN_DARK),
            ("Active sessions", stats[2], AMBER), ("Completed sessions", stats[3], GREEN),
            ("Revenue collected", f"₹{Decimal(str(stats[4])):,.2f}", GREEN),
            ("Completed unpaid sessions", stats[5], AMBER)]):
            c = self.stat_card(grid, label, val, "Live database result", accent)
            c.grid(row=i//3, column=i%3, sticky="nsew", padx=(0, 10), pady=(0, 10))
            grid.grid_columnconfigure(i%3, weight=1, uniform="report")
        box = self.panel(self.content, "Recent transactions")
        box.pack(fill="both", expand=True, pady=(8, 0))
        tree = self.make_tree(box, ("payment","session","vehicle","customer","amount","method","date","status"),
                              ("Payment ID","Session","Vehicle","Customer","Amount ₹","Method","Date","Status"), 10)
        self.fill_tree(tree, self.query("""
            SELECT p.payment_id,p.record_id,v.vehicle_number,c.customer_name,p.amount,p.payment_method,
                   DATE_FORMAT(p.payment_date,'%Y-%m-%d %H:%i'),p.payment_status
            FROM payments p JOIN parking_records pr ON pr.record_id=p.record_id
            JOIN vehicles v ON v.vehicle_id=pr.vehicle_id JOIN customers c ON c.customer_id=v.customer_id
            ORDER BY p.payment_id DESC LIMIT 250
        """))

    def ask_form(self, title, fields, initial=None, choices=None):
        """Simple modal form; fields is [(key,label,required), ...]."""
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=PANEL)
        win.transient(self)
        win.grab_set()
        entries = {}
        initial = initial or {}
        choices = choices or {}
        tk.Label(win, text=title, bg=PANEL, fg=TEXT, font=("Segoe UI Semibold", 15)).pack(
            anchor="w", padx=20, pady=(18, 8))
        form = tk.Frame(win, bg=PANEL)
        form.pack(fill="both", expand=True, padx=20, pady=8)
        for i, (key, label, required) in enumerate(fields):
            tk.Label(form, text=label + (" *" if required else ""), bg=PANEL, fg=MUTED).grid(
                row=i, column=0, sticky="w", pady=7, padx=(0, 16))
            if key in choices:
                widget = ttk.Combobox(form, values=choices[key], state="readonly", width=34)
                if initial.get(key) is not None:
                    widget.set(str(initial[key]))
            else:
                widget = tk.Entry(form, bg=ELEVATED, fg=TEXT, insertbackground=TEXT,
                                  relief="flat", width=37)
                if initial.get(key) is not None:
                    widget.insert(0, str(initial[key]))
            widget.grid(row=i, column=1, sticky="ew", ipady=6, pady=5)
            entries[key] = (widget, required)
        form.grid_columnconfigure(1, weight=1)
        result = {"values": None}
        def submit():
            vals = {}
            for key, (widget, required) in entries.items():
                value = widget.get().strip()
                if required and not value:
                    messagebox.showwarning("Required field", f"{key.replace('_',' ').title()} is required.", parent=win)
                    return
                vals[key] = value
            result["values"] = vals
            win.destroy()
        actions = tk.Frame(win, bg=PANEL)
        actions.pack(fill="x", padx=20, pady=(8, 18))
        self.make_button(actions, "Save", submit).pack(side="right", padx=(8, 0))
        self.make_button(actions, "Cancel", win.destroy, secondary=True).pack(side="right")
        win.update_idletasks()
        win.geometry(f"+{self.winfo_rootx()+160}+{self.winfo_rooty()+100}")
        self.wait_window(win)
        return result["values"]

    def register_vehicle(self):
        try:
            customers = self.query("SELECT customer_id,customer_name,phone FROM customers ORDER BY customer_name")
        except Error as e:
            messagebox.showerror("Database error", str(e)); return
        if not customers:
            messagebox.showinfo("Add customer first", "Register a customer before registering a vehicle.")
            self.add_customer()
            try:
                customers = self.query("SELECT customer_id,customer_name,phone FROM customers ORDER BY customer_name")
            except Error as e:
                messagebox.showerror("Database error", str(e)); return
        if not customers:
            return
        choices = {f"{c[0]} — {c[1]} ({c[2]})": c[0] for c in customers}
        options = list(choices.keys())
        data = self.ask_form("Register vehicle and park", [
            ("customer", "Customer", True), ("vehicle_number", "Registration number", True),
            ("vehicle_type", "Vehicle type", True), ("vehicle_model", "Vehicle model", False),
            ("slot_number", "Slot number (blank = first available)", False)],
            choices={"customer": options, "vehicle_type": ["Two-Wheeler", "Car", "SUV"]})
        if not data: return
        customer_id = choices[data["customer"]]
        veh_num = data["vehicle_number"].upper().strip()
        slot_type = "Two-Wheeler" if data["vehicle_type"] == "Two-Wheeler" else "Four-Wheeler"
        conn = None; cur = None
        try:
            conn = self.db(); conn.start_transaction(); cur = conn.cursor()
            cur.execute("SELECT vehicle_id FROM vehicles WHERE vehicle_number=%s", (veh_num,))
            existing = cur.fetchone()
            cur.execute("SELECT record_id FROM parking_records WHERE vehicle_id=%s AND parking_status='Active'",
                        (existing[0],)) if existing else None
            active = cur.fetchone() if existing else None
            if active:
                raise ValueError("This vehicle already has an active parking session.")
            cur.execute("SELECT slot_id,slot_number FROM parking_slots WHERE slot_type=%s AND slot_status='Available' ORDER BY slot_id",
                        (slot_type,))
            slots = cur.fetchall()
            if not slots: raise ValueError(f"No available {slot_type} slot.")
            chosen = next((s for s in slots if s[1].upper() == data["slot_number"].upper()), None) if data["slot_number"] else slots[0]
            if not chosen: raise ValueError("That slot is not available for this vehicle type.")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if existing:
                vehicle_id = existing[0]
                cur.execute("""UPDATE vehicles SET customer_id=%s,vehicle_type=%s,vehicle_model=%s,
                               entry_time=%s,exit_time=NULL WHERE vehicle_id=%s""",
                            (customer_id,data["vehicle_type"],data["vehicle_model"] or None,now,vehicle_id))
            else:
                cur.execute("""INSERT INTO vehicles(customer_id,vehicle_number,vehicle_type,vehicle_model,entry_time)
                               VALUES(%s,%s,%s,%s,%s)""",
                            (customer_id,veh_num,data["vehicle_type"],data["vehicle_model"] or None,now))
                vehicle_id = cur.lastrowid
            cur.execute("""INSERT INTO parking_records(vehicle_id,slot_id,entry_time,parking_fee,parking_status)
                           VALUES(%s,%s,%s,0.00,'Active')""", (vehicle_id,chosen[0],now))
            record_id = cur.lastrowid
            cur.execute("UPDATE parking_slots SET slot_status='Occupied' WHERE slot_id=%s AND slot_status='Available'",
                        (chosen[0],))
            if cur.rowcount != 1: raise ValueError("The selected slot was taken. Please refresh and try again.")
            conn.commit()
            messagebox.showinfo("Vehicle parked", f"Entry recorded.\nSession ID: {record_id}\nVehicle: {veh_num}\nSlot: {chosen[1]}")
            self.show_page(self.current_page)
        except (Error, ValueError) as e:
            if conn: conn.rollback()
            messagebox.showerror("Registration failed", str(e))
        finally:
            if cur: cur.close()
            if conn and conn.is_connected(): conn.close()

    def add_customer(self):
        data = self.ask_form("Add customer", [
            ("customer_name","Full name",True),("phone","Phone number",True),
            ("email","Email",False),("address","Address",False)])
        if not data: return
        if not data["phone"].isdigit() or len(data["phone"]) < 10:
            messagebox.showwarning("Invalid phone", "Enter a phone number with at least 10 digits."); return
        try:
            self.query("INSERT INTO customers(customer_name,phone,email,address) VALUES(%s,%s,%s,%s)",
                       (data["customer_name"],data["phone"],data["email"] or None,data["address"] or None),
                       fetch="none", commit=True)
            messagebox.showinfo("Saved", "Customer added successfully.")
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Could not add customer", str(e))

    def selected_values(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("Select a record", "Select a row first."); return None
        return tree.item(selected[0], "values")

    def edit_customer(self, tree):
        row = self.selected_values(tree)
        if not row: return
        data = self.ask_form("Edit customer", [
            ("customer_name","Full name",True),("phone","Phone number",True),
            ("email","Email",False),("address","Address",False)],
            {"customer_name":row[1],"phone":row[2],"email":row[3],"address":row[4]})
        if not data: return
        if not data["phone"].isdigit() or len(data["phone"]) < 10:
            messagebox.showwarning("Invalid phone", "Enter a phone number with at least 10 digits."); return
        try:
            self.query("UPDATE customers SET customer_name=%s,phone=%s,email=%s,address=%s WHERE customer_id=%s",
                       (data["customer_name"],data["phone"],data["email"] or None,data["address"] or None,row[0]),
                       fetch="none",commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Update failed", str(e))

    def delete_customer(self, tree):
        row = self.selected_values(tree)
        if not row: return
        if not messagebox.askyesno("Confirm deletion", f"Delete customer #{row[0]}?\nCustomers linked to vehicles or history will be protected by foreign keys."): return
        try:
            self.query("DELETE FROM customers WHERE customer_id=%s", (row[0],), fetch="none", commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Deletion blocked", f"Customer was not deleted. Related records may exist.\n\n{e}")

    def edit_vehicle(self, tree):
        row = self.selected_values(tree)
        if not row: return
        data = self.ask_form("Edit vehicle details", [
            ("vehicle_number","Registration number",True),("vehicle_type","Vehicle type",True),
            ("vehicle_model","Vehicle model",False)],
            {"vehicle_number":row[1],"vehicle_type":row[2],"vehicle_model":row[3]},
            {"vehicle_type":["Two-Wheeler","Car","SUV"]})
        if not data: return
        try:
            self.query("UPDATE vehicles SET vehicle_number=%s,vehicle_type=%s,vehicle_model=%s WHERE vehicle_id=%s",
                       (data["vehicle_number"].upper(),data["vehicle_type"],data["vehicle_model"] or None,row[0]),
                       fetch="none",commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Update failed", str(e))

    def delete_vehicle(self, tree):
        row = self.selected_values(tree)
        if not row: return
        if not messagebox.askyesno("Confirm deletion", f"Delete vehicle {row[1]}?\nHistorical sessions/payments are not deleted; MySQL foreign keys may block this action."): return
        try:
            self.query("DELETE FROM vehicles WHERE vehicle_id=%s", (row[0],), fetch="none", commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Deletion blocked", f"Vehicle was not deleted. Active or historical records may reference it.\n\n{e}")

    def add_slot(self):
        data = self.ask_form("Add parking slot", [
            ("slot_number","Slot number",True),("slot_type","Slot type",True)],
            choices={"slot_type":["Two-Wheeler","Four-Wheeler"]})
        if not data: return
        try:
            self.query("INSERT INTO parking_slots(slot_number,slot_type,slot_status) VALUES(%s,%s,'Available')",
                       (data["slot_number"].upper(),data["slot_type"]),fetch="none",commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Could not add slot", str(e))

    def edit_slot(self, tree):
        row = self.selected_values(tree)
        if not row: return
        data = self.ask_form("Edit parking slot", [
            ("slot_number","Slot number",True),("slot_type","Slot type",True),
            ("slot_status","Status",True)],
            {"slot_number":row[1],"slot_type":row[2],"slot_status":row[3]},
            {"slot_type":["Two-Wheeler","Four-Wheeler"],"slot_status":["Available","Occupied"]})
        if not data: return
        try:
            self.query("UPDATE parking_slots SET slot_number=%s,slot_type=%s,slot_status=%s WHERE slot_id=%s",
                       (data["slot_number"].upper(),data["slot_type"],data["slot_status"],row[0]),
                       fetch="none",commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Update failed", str(e))

    def delete_slot(self, tree):
        row = self.selected_values(tree)
        if not row: return
        if not messagebox.askyesno("Confirm deletion", f"Delete slot {row[1]}? Historical sessions may prevent deletion."): return
        try:
            self.query("DELETE FROM parking_slots WHERE slot_id=%s", (row[0],), fetch="none", commit=True)
            self.show_page(self.current_page)
        except Error as e: messagebox.showerror("Deletion blocked", f"Slot was not deleted. It may be occupied or referenced by parking history.\n\n{e}")

    def record_exit(self):
        veh = simpledialog.askstring("Record vehicle exit", "Vehicle registration number:", parent=self)
        if not veh: return
        conn = None; cur = None
        try:
            conn = self.db(); conn.start_transaction(); cur = conn.cursor()
            cur.execute("""SELECT pr.record_id,pr.vehicle_id,pr.slot_id,pr.entry_time,ps.slot_type,
                           ps.slot_number,v.vehicle_number
                           FROM parking_records pr JOIN vehicles v ON v.vehicle_id=pr.vehicle_id
                           JOIN parking_slots ps ON ps.slot_id=pr.slot_id
                           WHERE v.vehicle_number=%s AND pr.parking_status='Active'
                           ORDER BY pr.record_id DESC LIMIT 1""", (veh.strip().upper(),))
            row = cur.fetchone()
            if not row: raise ValueError("No active parking session was found for that vehicle.")
            record_id, vehicle_id, slot_id, entry, slot_type, slot_number, vehicle_number = row
            now = datetime.now()
            seconds = max(0, (now - entry).total_seconds())
            exact_hours = seconds / 3600
            billed_hours = max(1, math.ceil(exact_hours))
            rate = RATE_TWO_WHEELER if slot_type == "Two-Wheeler" else RATE_FOUR_WHEELER
            fee = (rate * billed_hours).quantize(Decimal("0.01"))
            cur.execute("""UPDATE parking_records SET exit_time=%s,duration_hours=%s,parking_fee=%s,
                           parking_status='Completed' WHERE record_id=%s AND parking_status='Active'""",
                        (now.strftime("%Y-%m-%d %H:%M:%S"), round(exact_hours,2), fee, record_id))
            if cur.rowcount != 1: raise ValueError("Session is no longer active. Refresh and try again.")
            cur.execute("UPDATE vehicles SET exit_time=%s WHERE vehicle_id=%s",
                        (now.strftime("%Y-%m-%d %H:%M:%S"), vehicle_id))
            cur.execute("UPDATE parking_slots SET slot_status='Available' WHERE slot_id=%s", (slot_id,))
            conn.commit()
            messagebox.showinfo("Exit recorded",
                f"Vehicle: {vehicle_number}\nSlot: {slot_number}\nElapsed: {exact_hours:.2f} hour(s)\n"
                f"Billed: {billed_hours} hour(s)\nFee: ₹{fee:.2f}\n\nYou can now record payment from Payments.")
            self.show_page(self.current_page)
        except (Error, ValueError) as e:
            if conn: conn.rollback()
            messagebox.showerror("Exit failed", str(e))
        finally:
            if cur: cur.close()
            if conn and conn.is_connected(): conn.close()

    def record_payment(self):
        try:
            unpaid = self.query("""
              SELECT pr.record_id,v.vehicle_number,c.customer_name,pr.parking_fee
              FROM parking_records pr JOIN vehicles v ON v.vehicle_id=pr.vehicle_id
              JOIN customers c ON c.customer_id=v.customer_id
              WHERE pr.parking_status='Completed'
              AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.record_id=pr.record_id AND p.payment_status='Successful')
              ORDER BY pr.record_id DESC
            """)
        except Error as e: messagebox.showerror("Database error", str(e)); return
        if not unpaid:
            messagebox.showinfo("No pending payments", "There are no completed sessions awaiting payment."); return
        opts = [f"Session {r[0]} — {r[1]} — {r[2]} — ₹{Decimal(str(r[3])):.2f}" for r in unpaid]
        lookup = {opts[i]: unpaid[i] for i in range(len(unpaid))}
        data = self.ask_form("Record payment", [
            ("session","Completed parking session",True),("amount","Amount paid (₹)",True),
            ("method","Payment method",True)],
            choices={"session":opts,"method":["Cash","UPI","Card"]})
        if not data: return
        rec = lookup[data["session"]]
        try:
            amount = Decimal(data["amount"]).quantize(Decimal("0.01"))
            due = Decimal(str(rec[3])).quantize(Decimal("0.01"))
            if amount <= 0: raise ValueError("Payment amount must be positive.")
            if amount != due: raise ValueError(f"The existing payment logic expects the full fee of ₹{due:.2f}.")
            conn = self.db(); cur = conn.cursor()
            try:
                conn.start_transaction()
                cur.execute("SELECT payment_id FROM payments WHERE record_id=%s AND payment_status='Successful' FOR UPDATE",
                            (rec[0],))
                if cur.fetchone(): raise ValueError("This session already has a successful payment.")
                cur.execute("""INSERT INTO payments(record_id,payment_date,amount,payment_method,payment_status)
                               VALUES(%s,%s,%s,%s,'Successful')""",
                            (rec[0],datetime.now().strftime("%Y-%m-%d %H:%M:%S"),amount,data["method"]))
                payment_id = cur.lastrowid
                conn.commit()
            except Exception:
                conn.rollback(); raise
            finally:
                cur.close(); conn.close()
            messagebox.showinfo("Payment recorded", f"Payment #{payment_id} recorded successfully.\nAmount: ₹{amount:.2f}")
            self.show_page(self.current_page)
        except (Error, ValueError, InvalidOperation) as e:
            messagebox.showerror("Payment failed", str(e))

    def receipt_for_selected(self, tree):
        row = self.selected_values(tree)
        if row: 
            self.show_page("Payment Receipts")
            self.receipt_id.delete(0, "end")
            self.receipt_id.insert(0, str(row[0]))
            self.load_receipt()

    def load_receipt(self):
        payment_id = self.receipt_id.get().strip()
        if not payment_id.isdigit():
            messagebox.showwarning("Payment ID required", "Enter a numeric Payment ID."); return
        try:
            row = self.query("""
              SELECT p.payment_id,p.payment_date,p.amount,p.payment_method,p.payment_status,
                pr.record_id,pr.entry_time,pr.exit_time,pr.duration_hours,pr.parking_fee,
                v.vehicle_number,v.vehicle_type,v.vehicle_model,c.customer_name,c.phone,c.email,
                ps.slot_number
              FROM payments p JOIN parking_records pr ON pr.record_id=p.record_id
              JOIN vehicles v ON v.vehicle_id=pr.vehicle_id JOIN customers c ON c.customer_id=v.customer_id
              JOIN parking_slots ps ON ps.slot_id=pr.slot_id WHERE p.payment_id=%s
            """, (int(payment_id),), fetch="one")
            if not row:
                messagebox.showinfo("Not found", f"No payment exists with ID {payment_id}."); return
            (pid,pdate,amount,method,status,rid,entry,exit_time,duration,fee,vehicle,vtype,model,
             customer,phone,email,slot) = row
            content = (
                "PARKFLOW — SMART PARKING OPERATIONS\n"
                + "="* fifty() + "\n"
                "PAYMENT RECEIPT\n\n"
                f"Receipt / Payment ID : {pid}\nPayment date         : {pdate}\nPayment status       : {status}\n\n"
                f"Customer             : {customer}\nPhone                : {phone}\nEmail                : {email or '-'}\n"
                f"Vehicle              : {vehicle}\nVehicle type         : {vtype} ({model or '-'})\n"
                f"Parking session ID   : {rid}\nParking slot         : {slot}\n"
                f"Entry time           : {entry}\nExit time            : {exit_time or '-'}\n"
                f"Duration (hours)     : {duration if duration is not None else '-'}\n"
                f"Parking fee          : ₹{Decimal(str(fee or 0)):.2f}\n"
                f"Amount paid          : ₹{Decimal(str(amount)):.2f}\nPayment method       : {method}\n"
                + "="* fifty() + "\nThank you for parking with PARKFLOW.\n"
            )
            self.receipt_text.delete("1.0", "end")
            self.receipt_text.insert("1.0", content)
        except Error as e: messagebox.showerror("Receipt error", str(e))

    def save_receipt(self):
        content = self.receipt_text.get("1.0", "end").strip()
        if not content or content.startswith("PARKFLOW\nSmart Parking"):
            messagebox.showinfo("No receipt", "Load a valid payment receipt first."); return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
              filetypes=[("Text files","*.txt")], initialfile=f"parkflow_receipt_{datetime.now():%Y%m%d_%H%M%S}.txt")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f: f.write(content + "\n")
                messagebox.showinfo("Receipt saved", f"Receipt saved to:\n{path}")
            except OSError as e: messagebox.showerror("Save failed", str(e))


def fifty():
    return 50


if __name__ == "__main__":
    app = ParkFlowApp()
    app.mainloop()
