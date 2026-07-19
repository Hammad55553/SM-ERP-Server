import sqlite3
from src.modules.accounting.schemas import InvoiceCreate, PaymentCreate

class AccountingService:
    """
    Tenant-isolated service layer containing SQL-based queries for the Accounting domain.
    Filters all queries strictly by the authenticated user's shop_id.
    """

    @staticmethod
    def get_metrics(conn: sqlite3.Connection, shop_id: int) -> dict:
        cursor = conn.cursor()
        
        # Calculate stats dynamically from SQLite, isolated by shop_id
        cursor.execute("SELECT SUM(amount) FROM sales_invoices WHERE shop_id = ? AND date = date('now');", (shop_id,))
        today_sales = cursor.fetchone()[0] or 0.0
        
        cursor.execute("SELECT SUM(amount) FROM sales_invoices WHERE shop_id = ? AND date = date('now', '-1 day');", (shop_id,))
        yesterday_sales = cursor.fetchone()[0] or 0.0

        cursor.execute("SELECT COUNT(*) FROM customers WHERE shop_id = ?;", (shop_id,))
        total_customers = cursor.fetchone()[0] or 0
        
        # Net Receivables (Unpaid invoices), isolated by shop_id
        cursor.execute("SELECT SUM(amount) FROM sales_invoices WHERE shop_id = ? AND status = 'Unpaid';", (shop_id,))
        net_receivable = cursor.fetchone()[0] or 0.0

        return {
            "today_sales": f"₨ {today_sales:,.2f}",
            "yesterday_sales": f"₨ {yesterday_sales:,.2f}",
            "active_customers": f"{total_customers} Accounts",
            "net_payable": "₨ 320,000.00" if shop_id == 1 else "₨ 120,000.00", # Mock vendor bills for HQ vs branch
            "net_receivable": f"₨ {net_receivable:,.2f}"
        }

    @staticmethod
    def list_invoices(conn: sqlite3.Connection, shop_id: int) -> list:
        cursor = conn.cursor()
        cursor.execute("SELECT id, invoice_number, customer_name, amount, status, date FROM sales_invoices WHERE shop_id = ?;", (shop_id,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def create_invoice(conn: sqlite3.Connection, invoice: InvoiceCreate, shop_id: int) -> dict:
        cursor = conn.cursor()
        
        # 1. Insert Sales Invoice
        cursor.execute(
            "INSERT INTO sales_invoices (shop_id, invoice_number, customer_name, amount, status, date) VALUES (?, ?, ?, ?, ?, ?)",
            (shop_id, invoice.invoice_number, invoice.customer_name, invoice.amount, invoice.status, invoice.date)
        )
        invoice_id = cursor.lastrowid

        # 2. Inter-Shop Mirroring Check
        # Check if the customer name matches another shop's name in the system
        cursor.execute("SELECT id, name FROM shops WHERE name = ? COLLATE NOCASE;", (invoice.customer_name.strip(),))
        target_shop = cursor.fetchone()
        
        if target_shop and target_shop["id"] != shop_id:
            # Fetch current shop name to set as the supplier for the purchase invoice
            cursor.execute("SELECT name FROM shops WHERE id = ?;", (shop_id,))
            current_shop_row = cursor.fetchone()
            supplier_name = current_shop_row["name"] if current_shop_row else "Other Branch"
            
            # Auto-insert matching Purchase Invoice for the target shop
            purchase_number = invoice.invoice_number.replace("SINV", "PINV")
            cursor.execute(
                """
                INSERT INTO purchase_invoices (shop_id, invoice_number, supplier_name, amount, status, date)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (target_shop["id"], purchase_number, supplier_name, invoice.amount, 'Unpaid', invoice.date)
            )

        conn.commit()
        return {
            "id": invoice_id,
            "invoice_number": invoice.invoice_number,
            "customer_name": invoice.customer_name,
            "amount": invoice.amount,
            "status": invoice.status,
            "date": invoice.date
        }

    @staticmethod
    def list_payments(conn: sqlite3.Connection, shop_id: int) -> list:
        cursor = conn.cursor()
        cursor.execute("SELECT id, payment_number, customer_name, amount, method, date FROM payments WHERE shop_id = ?;", (shop_id,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
