import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import json
from datetime import datetime
import os

# ─── Database Setup ──────────────────────────────────────────────────────────

DB_FILE = "medicine_store.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS medicines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        company TEXT,
        batch_no TEXT,
        expiry_date TEXT,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        location TEXT NOT NULL,
        category TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_no TEXT UNIQUE,
        customer_name TEXT,
        items TEXT,
        subtotal REAL,
        tax REAL,
        total REAL,
        date TEXT
    )''')
    conn.commit()
    conn.close()

def get_conn():
    return sqlite3.connect(DB_FILE)

# ─── Location Helpers ────────────────────────────────────────────────────────

RACK_OPTIONS = (
    ["Row 1 (Common Medicines)"] +
    [f"Rack {chr(i)}" for i in range(ord('A'), ord('Z')+1)] +
    [f"Rack {chr(i)}1" for i in range(ord('A'), ord('Z')+1)]
)

# ─── Main Application ─────────────────────────────────────────────────────────

class MedicalStoreApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("💊 Medical Store Manager")
        self.geometry("1100x680")
        self.configure(bg="#f0f4f8")
        self.resizable(True, True)
        init_db()
        self._build_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg="#1a73e8", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="💊 Medical Store Manager", font=("Helvetica", 20, "bold"),
                 bg="#1a73e8", fg="white").pack()

        # Tabs
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook.Tab", font=("Helvetica", 11, "bold"), padding=[14, 6])
        style.configure("TNotebook", background="#f0f4f8")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_inventory = tk.Frame(nb, bg="#f0f4f8")
        self.tab_billing   = tk.Frame(nb, bg="#f0f4f8")
        self.tab_history   = tk.Frame(nb, bg="#f0f4f8")
        self.tab_location  = tk.Frame(nb, bg="#f0f4f8")

        nb.add(self.tab_inventory, text="📦 Inventory")
        nb.add(self.tab_billing,   text="🧾 New Bill")
        nb.add(self.tab_history,   text="📋 Bill History")
        nb.add(self.tab_location,  text="📍 Find Medicine")

        self._build_inventory_tab()
        self._build_billing_tab()
        self._build_history_tab()
        self._build_location_tab()

    # ══════════════════ INVENTORY TAB ══════════════════

    def _build_inventory_tab(self):
        f = self.tab_inventory

        # ── Form ──
        form = tk.LabelFrame(f, text=" Add / Edit Medicine ", bg="#f0f4f8",
                             font=("Helvetica", 10, "bold"), fg="#1a73e8", padx=10, pady=8)
        form.pack(fill="x", padx=10, pady=(10, 4))

        labels = ["Name*", "Company", "Batch No", "Expiry (MM/YYYY)",
                  "Price (₹)*", "Quantity*", "Location*", "Category"]
        self.inv_vars = {}
        for i, lbl in enumerate(labels):
            r, c = divmod(i, 4)
            tk.Label(form, text=lbl, bg="#f0f4f8", font=("Helvetica", 9)).grid(
                row=r*2, column=c, sticky="w", padx=6, pady=(4,0))
            key = lbl.replace("*","").strip().lower().replace(" ","_").replace("(","").replace(")","").replace("/","_")
            if lbl == "Location*":
                var = tk.StringVar(value=RACK_OPTIONS[0])
                w = ttk.Combobox(form, textvariable=var, values=RACK_OPTIONS, width=18, state="readonly")
            else:
                var = tk.StringVar()
                w = tk.Entry(form, textvariable=var, width=20, relief="solid", bd=1)
            w.grid(row=r*2+1, column=c, padx=6, pady=(0,4))
            self.inv_vars[key] = var

        self._inv_edit_id = None

        btn_row = tk.Frame(form, bg="#f0f4f8")
        btn_row.grid(row=6, column=0, columnspan=4, pady=6)
        tk.Button(btn_row, text="➕ Add Medicine", command=self._add_medicine,
                  bg="#1a73e8", fg="white", font=("Helvetica", 10, "bold"),
                  relief="flat", padx=14, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, text="✏️ Update", command=self._update_medicine,
                  bg="#34a853", fg="white", font=("Helvetica", 10, "bold"),
                  relief="flat", padx=14, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, text="🗑️ Delete", command=self._delete_medicine,
                  bg="#ea4335", fg="white", font=("Helvetica", 10, "bold"),
                  relief="flat", padx=14, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, text="🔄 Clear", command=self._clear_inv_form,
                  bg="#9e9e9e", fg="white", font=("Helvetica", 10, "bold"),
                  relief="flat", padx=14, pady=4).pack(side="left", padx=6)

        # ── Search ──
        sf = tk.Frame(f, bg="#f0f4f8")
        sf.pack(fill="x", padx=10, pady=4)
        tk.Label(sf, text="🔍 Search:", bg="#f0f4f8", font=("Helvetica", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self._load_medicines())
        tk.Entry(sf, textvariable=self.search_var, width=30, relief="solid", bd=1).pack(side="left", padx=6)

        # ── Table ──
        cols = ("ID","Name","Company","Batch","Expiry","Price","Qty","Location","Category")
        self.inv_tree = ttk.Treeview(f, columns=cols, show="headings", height=12)
        widths = [40,160,120,90,90,80,60,120,100]
        for col, w in zip(cols, widths):
            self.inv_tree.heading(col, text=col)
            self.inv_tree.column(col, width=w, anchor="center")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.inv_tree.yview)
        self.inv_tree.configure(yscrollcommand=sb.set)
        self.inv_tree.pack(side="left", fill="both", expand=True, padx=(10,0), pady=4)
        sb.pack(side="left", fill="y", pady=4)
        self.inv_tree.bind("<<TreeviewSelect>>", self._on_inv_select)

        self._load_medicines()

    def _add_medicine(self):
        v = self._get_inv_values()
        if not v: return
        conn = get_conn()
        conn.execute("INSERT INTO medicines (name,company,batch_no,expiry_date,price,quantity,location,category) VALUES (?,?,?,?,?,?,?,?)", v)
        conn.commit(); conn.close()
        self._load_medicines(); self._clear_inv_form()
        messagebox.showinfo("Success", "Medicine added successfully!")

    def _update_medicine(self):
        if not self._inv_edit_id:
            messagebox.showwarning("Select", "Select a medicine to update."); return
        v = self._get_inv_values()
        if not v: return
        conn = get_conn()
        conn.execute("UPDATE medicines SET name=?,company=?,batch_no=?,expiry_date=?,price=?,quantity=?,location=?,category=? WHERE id=?",
                     (*v, self._inv_edit_id))
        conn.commit(); conn.close()
        self._load_medicines(); self._clear_inv_form()
        messagebox.showinfo("Updated", "Medicine updated!")

    def _delete_medicine(self):
        if not self._inv_edit_id:
            messagebox.showwarning("Select", "Select a medicine to delete."); return
        if messagebox.askyesno("Confirm", "Delete this medicine?"):
            conn = get_conn()
            conn.execute("DELETE FROM medicines WHERE id=?", (self._inv_edit_id,))
            conn.commit(); conn.close()
            self._load_medicines(); self._clear_inv_form()

    def _get_inv_values(self):
        n  = self.inv_vars["name"].get().strip()
        pr = self.inv_vars["price_₹"].get().strip()
        qt = self.inv_vars["quantity"].get().strip()
        lc = self.inv_vars["location"].get().strip()
        if not n or not pr or not qt or not lc:
            messagebox.showwarning("Required", "Name, Price, Quantity and Location are required."); return None
        try: pr = float(pr)
        except: messagebox.showwarning("Error", "Price must be a number."); return None
        try: qt = int(qt)
        except: messagebox.showwarning("Error", "Quantity must be a whole number."); return None
        return (n,
                self.inv_vars["company"].get().strip(),
                self.inv_vars["batch_no"].get().strip(),
                self.inv_vars["expiry_mm_yyyy"].get().strip(),
                pr, qt, lc,
                self.inv_vars["category"].get().strip())

    def _clear_inv_form(self):
        for k, v in self.inv_vars.items():
            if k == "location":
                v.set(RACK_OPTIONS[0])
            else:
                v.set("")
        self._inv_edit_id = None

    def _on_inv_select(self, _event):
        sel = self.inv_tree.selection()
        if not sel: return
        row = self.inv_tree.item(sel[0])["values"]
        self._inv_edit_id = row[0]
        keys = list(self.inv_vars.keys())
        data = [row[1],row[2],row[3],row[4],row[5],row[6],row[7],row[8]]
        for k, val in zip(keys, data):
            self.inv_vars[k].set(val if val else "")

    def _load_medicines(self):
        for i in self.inv_tree.get_children():
            self.inv_tree.delete(i)
        q = self.search_var.get().strip()
        conn = get_conn()
        if q:
            rows = conn.execute("SELECT * FROM medicines WHERE name LIKE ? OR location LIKE ? OR category LIKE ?",
                                (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
        else:
            rows = conn.execute("SELECT * FROM medicines").fetchall()
        conn.close()
        for row in rows:
            tag = "low" if row[6] < 10 else ""
            self.inv_tree.insert("", "end", values=row, tags=(tag,))
        self.inv_tree.tag_configure("low", foreground="#ea4335")

    # ══════════════════ BILLING TAB ══════════════════

    def _build_billing_tab(self):
        f = self.tab_billing

        top = tk.Frame(f, bg="#f0f4f8")
        top.pack(fill="x", padx=10, pady=8)
        tk.Label(top, text="Customer Name:", bg="#f0f4f8", font=("Helvetica", 10)).pack(side="left")
        self.cust_var = tk.StringVar()
        tk.Entry(top, textvariable=self.cust_var, width=25, relief="solid", bd=1).pack(side="left", padx=6)

        tk.Label(top, text="Tax %:", bg="#f0f4f8", font=("Helvetica", 10)).pack(side="left", padx=(20,4))
        self.tax_var = tk.StringVar(value="18")
        tk.Entry(top, textvariable=self.tax_var, width=6, relief="solid", bd=1).pack(side="left")

        # Item entry
        ie = tk.LabelFrame(f, text=" Add Item to Bill ", bg="#f0f4f8",
                           font=("Helvetica", 10, "bold"), fg="#1a73e8", padx=10, pady=6)
        ie.pack(fill="x", padx=10, pady=4)

        tk.Label(ie, text="Medicine:", bg="#f0f4f8").grid(row=0, column=0, sticky="w")
        self.bill_med_var = tk.StringVar()
        self.bill_med_cb  = ttk.Combobox(ie, textvariable=self.bill_med_var, width=28, state="readonly")
        self.bill_med_cb.grid(row=0, column=1, padx=6)
        self.bill_med_cb.bind("<<ComboboxSelected>>", self._on_bill_med_select)

        tk.Label(ie, text="Qty:", bg="#f0f4f8").grid(row=0, column=2, sticky="w", padx=(10,0))
        self.bill_qty_var = tk.StringVar(value="1")
        tk.Entry(ie, textvariable=self.bill_qty_var, width=6, relief="solid", bd=1).grid(row=0, column=3, padx=4)

        tk.Label(ie, text="Price:", bg="#f0f4f8").grid(row=0, column=4, sticky="w", padx=(10,0))
        self.bill_price_lbl = tk.Label(ie, text="₹0.00", bg="#f0f4f8", font=("Helvetica", 10, "bold"))
        self.bill_price_lbl.grid(row=0, column=5, padx=6)

        tk.Button(ie, text="➕ Add", command=self._add_bill_item,
                  bg="#1a73e8", fg="white", relief="flat", padx=10).grid(row=0, column=6, padx=8)

        # Bill table
        cols = ("Medicine", "Qty", "Unit Price", "Amount")
        self.bill_tree = ttk.Treeview(f, columns=cols, show="headings", height=10)
        for col, w in zip(cols, [300, 80, 120, 120]):
            self.bill_tree.heading(col, text=col)
            self.bill_tree.column(col, width=w, anchor="center")
        sb2 = ttk.Scrollbar(f, orient="vertical", command=self.bill_tree.yview)
        self.bill_tree.configure(yscrollcommand=sb2.set)
        self.bill_tree.pack(side="left", fill="both", expand=True, padx=(10,0), pady=6)
        sb2.pack(side="left", fill="y", pady=6)

        # Summary + buttons
        bot = tk.Frame(f, bg="#f0f4f8")
        bot.pack(fill="x", padx=10, pady=6)

        self.subtotal_lbl = tk.Label(bot, text="Subtotal: ₹0.00", bg="#f0f4f8", font=("Helvetica", 11))
        self.subtotal_lbl.pack(side="left", padx=10)
        self.tax_lbl = tk.Label(bot, text="Tax: ₹0.00", bg="#f0f4f8", font=("Helvetica", 11))
        self.tax_lbl.pack(side="left", padx=10)
        self.total_lbl = tk.Label(bot, text="TOTAL: ₹0.00", bg="#f0f4f8",
                                  font=("Helvetica", 13, "bold"), fg="#1a73e8")
        self.total_lbl.pack(side="left", padx=10)

        tk.Button(bot, text="❌ Remove Item", command=self._remove_bill_item,
                  bg="#ea4335", fg="white", relief="flat", padx=10).pack(side="right", padx=6)
        tk.Button(bot, text="🧾 Generate Bill", command=self._generate_bill,
                  bg="#34a853", fg="white", font=("Helvetica", 11, "bold"),
                  relief="flat", padx=14, pady=4).pack(side="right", padx=6)
        tk.Button(bot, text="🔄 Clear", command=self._clear_bill,
                  bg="#9e9e9e", fg="white", relief="flat", padx=10).pack(side="right", padx=6)

        self._bill_items = []
        self._refresh_bill_meds()

    def _refresh_bill_meds(self):
        conn = get_conn()
        meds = conn.execute("SELECT id, name, price, quantity FROM medicines WHERE quantity > 0").fetchall()
        conn.close()
        self._med_map = {f"{m[1]} (Stock: {m[3]})": m for m in meds}
        self.bill_med_cb["values"] = list(self._med_map.keys())

    def _on_bill_med_select(self, _e):
        key = self.bill_med_var.get()
        if key in self._med_map:
            price = self._med_map[key][2]
            self.bill_price_lbl.config(text=f"₹{price:.2f}")

    def _add_bill_item(self):
        key = self.bill_med_var.get()
        if key not in self._med_map:
            messagebox.showwarning("Select", "Please select a medicine."); return
        med = self._med_map[key]
        try: qty = int(self.bill_qty_var.get())
        except: messagebox.showwarning("Error", "Enter valid quantity."); return
        if qty <= 0: messagebox.showwarning("Error", "Quantity must be > 0."); return
        if qty > med[3]:
            messagebox.showwarning("Stock", f"Only {med[3]} units available."); return
        amt = qty * med[2]
        self._bill_items.append({"id": med[0], "name": med[1], "qty": qty, "price": med[2], "amount": amt})
        self.bill_tree.insert("", "end", values=(med[1], qty, f"₹{med[2]:.2f}", f"₹{amt:.2f}"))
        self._update_totals()

    def _remove_bill_item(self):
        sel = self.bill_tree.selection()
        if not sel: return
        idx = self.bill_tree.index(sel[0])
        self._bill_items.pop(idx)
        self.bill_tree.delete(sel[0])
        self._update_totals()

    def _update_totals(self):
        sub = sum(i["amount"] for i in self._bill_items)
        try: tax_pct = float(self.tax_var.get())
        except: tax_pct = 0
        tax = sub * tax_pct / 100
        total = sub + tax
        self.subtotal_lbl.config(text=f"Subtotal: ₹{sub:.2f}")
        self.tax_lbl.config(text=f"Tax ({tax_pct}%): ₹{tax:.2f}")
        self.total_lbl.config(text=f"TOTAL: ₹{total:.2f}")

    def _generate_bill(self):
        if not self._bill_items:
            messagebox.showwarning("Empty", "Add at least one item."); return
        cust  = self.cust_var.get().strip() or "Walk-in Customer"
        sub   = sum(i["amount"] for i in self._bill_items)
        try: tax_pct = float(self.tax_var.get())
        except: tax_pct = 0
        tax   = sub * tax_pct / 100
        total = sub + tax
        bill_no = f"BILL-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Save bill
        conn = get_conn()
        conn.execute("INSERT INTO bills (bill_no,customer_name,items,subtotal,tax,total,date) VALUES (?,?,?,?,?,?,?)",
                     (bill_no, cust, json.dumps(self._bill_items), sub, tax, total,
                      datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        # Update stock
        for item in self._bill_items:
            conn.execute("UPDATE medicines SET quantity = quantity - ? WHERE id=?",
                         (item["qty"], item["id"]))
        conn.commit(); conn.close()

        # Show bill window
        self._show_bill_window(bill_no, cust, self._bill_items, sub, tax, tax_pct, total)
        self._clear_bill()
        self._load_medicines()
        self._load_history()

    def _show_bill_window(self, bill_no, cust, items, sub, tax, tax_pct, total):
        win = tk.Toplevel(self)
        win.title("🧾 Bill")
        win.geometry("500x600")
        win.configure(bg="white")

        txt = tk.Text(win, font=("Courier", 11), bg="white", relief="flat", padx=20, pady=10)
        txt.pack(fill="both", expand=True)

        line = "=" * 50
        txt.insert("end", f"\n{'MEDICAL STORE':^50}\n")
        txt.insert("end", f"{line}\n")
        txt.insert("end", f"Bill No : {bill_no}\n")
        txt.insert("end", f"Date    : {datetime.now().strftime('%d-%m-%Y %H:%M')}\n")
        txt.insert("end", f"Customer: {cust}\n")
        txt.insert("end", f"{line}\n")
        txt.insert("end", f"{'Medicine':<28}{'Qty':>4}{'Price':>9}{'Amt':>9}\n")
        txt.insert("end", f"{'-'*50}\n")
        for it in items:
            txt.insert("end", f"{it['name']:<28}{it['qty']:>4}₹{it['price']:>7.2f}₹{it['amount']:>7.2f}\n")
        txt.insert("end", f"{line}\n")
        txt.insert("end", f"{'Subtotal':>40}: ₹{sub:>8.2f}\n")
        txt.insert("end", f"{'Tax ('+str(tax_pct)+'%)':>40}: ₹{tax:>8.2f}\n")
        txt.insert("end", f"{'TOTAL':>40}: ₹{total:>8.2f}\n")
        txt.insert("end", f"{line}\n")
        txt.insert("end", "\n      Thank you for your purchase!\n")
        txt.config(state="disabled")

        tk.Button(win, text="Close", command=win.destroy,
                  bg="#1a73e8", fg="white", relief="flat", padx=20, pady=4).pack(pady=10)

    def _clear_bill(self):
        self._bill_items = []
        for i in self.bill_tree.get_children():
            self.bill_tree.delete(i)
        self.cust_var.set("")
        self.bill_med_var.set("")
        self.bill_qty_var.set("1")
        self.bill_price_lbl.config(text="₹0.00")
        self._update_totals()
        self._refresh_bill_meds()

    # ══════════════════ HISTORY TAB ══════════════════

    def _build_history_tab(self):
        f = self.tab_history

        cols = ("Bill No", "Customer", "Date", "Subtotal", "Tax", "Total")
        self.hist_tree = ttk.Treeview(f, columns=cols, show="headings", height=16)
        for col, w in zip(cols, [180,180,160,100,100,120]):
            self.hist_tree.heading(col, text=col)
            self.hist_tree.column(col, width=w, anchor="center")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.hist_tree.yview)
        self.hist_tree.configure(yscrollcommand=sb.set)
        self.hist_tree.pack(side="left", fill="both", expand=True, padx=(10,0), pady=10)
        sb.pack(side="left", fill="y", pady=10)
        self.hist_tree.bind("<Double-1>", self._view_bill_detail)

        self._bills_data = []
        self._load_history()

    def _load_history(self):
        for i in self.hist_tree.get_children():
            self.hist_tree.delete(i)
        conn = get_conn()
        rows = conn.execute("SELECT bill_no,customer_name,date,subtotal,tax,total,items FROM bills ORDER BY id DESC").fetchall()
        conn.close()
        self._bills_data = rows
        for r in rows:
            self.hist_tree.insert("", "end", values=(r[0],r[1],r[2],f"₹{r[3]:.2f}",f"₹{r[4]:.2f}",f"₹{r[5]:.2f}"))

    def _view_bill_detail(self, _e):
        sel = self.hist_tree.selection()
        if not sel: return
        idx  = self.hist_tree.index(sel[0])
        row  = self._bills_data[idx]
        items = json.loads(row[6])
        sub   = row[3]; tax = row[4]; total = row[5]
        tax_pct = round((tax / sub * 100) if sub else 0, 1)
        self._show_bill_window(row[0], row[1], items, sub, tax, tax_pct, total)

    # ══════════════════ LOCATION TAB ══════════════════

    def _build_location_tab(self):
        f = self.tab_location

        top = tk.Frame(f, bg="#f0f4f8")
        top.pack(fill="x", padx=10, pady=10)

        tk.Label(top, text="Search by Name or Location:", bg="#f0f4f8",
                 font=("Helvetica", 11)).pack(side="left")
        self.loc_search = tk.StringVar()
        self.loc_search.trace("w", lambda *a: self._search_location())
        tk.Entry(top, textvariable=self.loc_search, width=30, relief="solid", bd=1,
                 font=("Helvetica", 11)).pack(side="left", padx=8)

        # Rack visual
        info_frame = tk.LabelFrame(f, text=" 🗺️  Rack Layout ", bg="#f0f4f8",
                                   font=("Helvetica", 10, "bold"), fg="#1a73e8", padx=10, pady=8)
        info_frame.pack(fill="x", padx=10, pady=4)
        layout_txt = (
            "Row 1       → Common Medicines (Paracetamol, Aspirin, etc.)\n"
            "Rack A–Z    → Primary racks (front)\n"
            "Rack A1–Z1  → Secondary racks (back)"
        )
        tk.Label(info_frame, text=layout_txt, bg="#f0f4f8", font=("Courier", 10),
                 justify="left").pack(anchor="w")

        # Results table
        cols = ("Name","Company","Qty","Location","Category","Expiry")
        self.loc_tree = ttk.Treeview(f, columns=cols, show="headings", height=14)
        for col, w in zip(cols, [200,140,60,130,120,100]):
            self.loc_tree.heading(col, text=col)
            self.loc_tree.column(col, width=w, anchor="center")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.loc_tree.yview)
        self.loc_tree.configure(yscrollcommand=sb.set)
        self.loc_tree.pack(side="left", fill="both", expand=True, padx=(10,0), pady=6)
        sb.pack(side="left", fill="y", pady=6)

        self._search_location()

    def _search_location(self):
        for i in self.loc_tree.get_children():
            self.loc_tree.delete(i)
        q = self.loc_search.get().strip()
        conn = get_conn()
        if q:
            rows = conn.execute(
                "SELECT name,company,quantity,location,category,expiry_date FROM medicines "
                "WHERE name LIKE ? OR location LIKE ?", (f"%{q}%", f"%{q}%")).fetchall()
        else:
            rows = conn.execute(
                "SELECT name,company,quantity,location,category,expiry_date FROM medicines "
                "ORDER BY location").fetchall()
        conn.close()
        for row in rows:
            tag = "low" if row[2] < 10 else ""
            self.loc_tree.insert("", "end", values=row, tags=(tag,))
        self.loc_tree.tag_configure("low", foreground="#ea4335")


# ─── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = MedicalStoreApp()
    app.mainloop()