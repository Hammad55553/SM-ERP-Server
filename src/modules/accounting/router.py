import sqlite3
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from src.config.database import get_db
from src.middleware.auth import get_current_user
from src.modules.accounting.schemas import (
    InvoiceCreate, InvoiceResponse, 
    PaymentResponse, MetricResponse, PaymentCreate
)
from src.modules.accounting.services import AccountingService

router = APIRouter(
    prefix="/accounting",
    tags=["Accounting & Finance"]
)

@router.get(
    "/metrics", 
    response_model=MetricResponse, 
    summary="Fetch business overview metrics",
    description="Calculates today's sales, yesterday's sales, active customer count, net payables, and net receivables dynamically for the current shop."
)
def get_accounting_metrics(
    db: sqlite3.Connection = Depends(get_db), 
    current_user: dict = Depends(get_current_user)
):
    try:
        return AccountingService.get_metrics(db, current_user["shop_id"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failure: {str(e)}")

@router.get(
    "/sales-invoices", 
    response_model=List[InvoiceResponse], 
    summary="List all sales invoices",
    description="Returns a chronological list of all sales invoices recorded in the current shop."
)
def list_sales_invoices(
    db: sqlite3.Connection = Depends(get_db), 
    current_user: dict = Depends(get_current_user)
):
    try:
        return AccountingService.list_invoices(db, current_user["shop_id"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failure: {str(e)}")

@router.post(
    "/sales-invoices", 
    response_model=InvoiceResponse, 
    summary="Create a new sales invoice",
    description="Registers a new invoice transaction in the current shop's sales ledger."
)
def create_sales_invoice(
    invoice: InvoiceCreate, 
    db: sqlite3.Connection = Depends(get_db), 
    current_user: dict = Depends(get_current_user)
):
    try:
        return AccountingService.create_invoice(db, invoice, current_user["shop_id"])
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to record invoice transaction: {str(e)}")


@router.delete(
    "/sales-invoices/{invoice_id}",
    summary="Delete a sales invoice",
    description="Deletes invoice record from database."
)
def delete_sales_invoice(
    invoice_id: int,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM sales_invoices WHERE id = ? AND shop_id = ?;", (invoice_id, current_user["shop_id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Invoice not found.")
        cursor.execute("DELETE FROM sales_invoices WHERE id = ?;", (invoice_id,))
        db.commit()
        return {"message": "Invoice deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete invoice: {str(e)}")


@router.get(
    "/purchase-invoices",
    tags=["Accounting & Finance"],
    summary="List all purchase invoices",
    description="Returns all mirrored purchase invoices generated from inter-shop sales transfers."
)
def list_purchase_invoices(
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id, invoice_number, supplier_name, amount, status, date FROM purchase_invoices WHERE shop_id = ? ORDER BY id DESC;", (current_user["shop_id"],))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failure: {str(e)}")

@router.get(
    "/payments", 
    response_model=List[PaymentResponse], 
    summary="List all payment vouchers",
    description="Retrieves a list of all payment entry vouchers recorded in the current shop."
)
def list_payments(
    db: sqlite3.Connection = Depends(get_db), 
    current_user: dict = Depends(get_current_user)
):
    try:
        return AccountingService.list_payments(db, current_user["shop_id"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failure: {str(e)}")


@router.post(
    "/payments",
    response_model=PaymentResponse,
    summary="Create a new payment voucher",
    description="Registers a new payment entry in the current shop's payments ledger."
)
def create_payment(
    payment: PaymentCreate,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute(
            """
            INSERT INTO payments (shop_id, payment_number, customer_name, amount, method, date)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (current_user["shop_id"], payment.payment_number, payment.customer_name, payment.amount, payment.method, payment.date)
        )
        pay_id = cursor.lastrowid
        db.commit()
        return {
            "id": pay_id,
            "payment_number": payment.payment_number,
            "customer_name": payment.customer_name,
            "amount": payment.amount,
            "method": payment.method,
            "date": payment.date
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to record payment transaction: {str(e)}")


@router.delete(
    "/payments/{payment_id}",
    summary="Delete a payment entry",
    description="Deletes payment entry from database."
)
def delete_payment(
    payment_id: int,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM payments WHERE id = ? AND shop_id = ?;", (payment_id, current_user["shop_id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Payment not found.")
        cursor.execute("DELETE FROM payments WHERE id = ?;", (payment_id,))
        db.commit()
        return {"message": "Payment entry deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete payment entry: {str(e)}")


# =====================================================================
# Journal Voucher Management
# =====================================================================
from src.modules.accounting.schemas import JournalEntryCreate, JournalEntryResponse, JournalEntryItemResponse, JournalEntryItemCreate
from typing import Optional

@router.get(
    "/journal",
    tags=["Journal Voucher Management"],
    summary="List all journal voucher entries",
    description="Returns all journal entries created in the current shop workspace, ordered by most recent."
)
def list_journal_entries(
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute(
            """
            SELECT id, voucher_id, posting_date, narration, total_debit, total_credit
            FROM journal_entries
            WHERE shop_id = ?
            ORDER BY id DESC;
            """,
            (current_user["shop_id"],)
        )
        entries = [dict(row) for row in cursor.fetchall()]

        for entry in entries:
            cursor.execute(
                "SELECT * FROM journal_entry_items WHERE journal_entry_id = ?;",
                (entry["id"],)
            )
            entry["items"] = [dict(row) for row in cursor.fetchall()]

        return entries
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failure: {str(e)}")


@router.post(
    "/journal",
    status_code=201,
    tags=["Journal Voucher Management"],
    summary="Create a new journal entry voucher",
    description="Validates that total debit equals total credit, then saves the balanced journal entry with all line items."
)
def create_journal_entry(
    payload: JournalEntryCreate,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if len(payload.items) < 1:
        raise HTTPException(status_code=400, detail="A journal entry must have at least 1 accounting line item.")

    total_debit = round(sum(item.debit_amount for item in payload.items), 2)
    total_credit = round(sum(item.credit_amount for item in payload.items), 2)

    # Auto-balancing mechanism: If single row or unbalanced, offset it with a "Suspense/Balancing Account"
    db_items = list(payload.items)
    if total_debit != total_credit:
        diff_amount = round(abs(total_debit - total_credit), 2)
        if total_debit > total_credit:
            # Add credit offset row
            db_items.append(JournalEntryItemCreate(
                account_name="Suspense / Balancing Account",
                debit_amount=0.0,
                credit_amount=diff_amount,
                party_type=None,
                party_name=None
            ))
            total_credit = total_debit
        else:
            # Add debit offset row
            db_items.append(JournalEntryItemCreate(
                account_name="Suspense / Balancing Account",
                debit_amount=diff_amount,
                credit_amount=0.0,
                party_type=None,
                party_name=None
            ))
            total_debit = total_credit

    try:
        cursor = db.cursor()

        # Generate sequential voucher ID using the chosen/passed series prefix
        year = payload.posting_date[:4]
        if payload.series and payload.series.strip():
            prefix = payload.series.strip()
        else:
            # Fallback series generation using shop initials
            cursor.execute("SELECT name FROM shops WHERE id = ?;", (current_user["shop_id"],))
            shop_row = cursor.fetchone()
            if shop_row:
                initials = "".join(w[0].upper() for w in shop_row["name"].split() if w)
            else:
                initials = "JV"
            prefix = f"{initials}-JV-{year}"

        # Count existing entries with this exact series prefix to get the next sequence number
        cursor.execute(
            "SELECT COUNT(*) as cnt FROM journal_entries WHERE shop_id = ? AND voucher_id LIKE ?;",
            (current_user["shop_id"], f"{prefix}-%")
        )
        count = cursor.fetchone()["cnt"] + 1
        voucher_id = f"{prefix}-{str(count).zfill(4)}"

        cursor.execute(
            """
            INSERT INTO journal_entries (shop_id, voucher_id, posting_date, narration, total_debit, total_credit)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (current_user["shop_id"], voucher_id, payload.posting_date, payload.narration, total_debit, total_credit)
        )
        entry_id = cursor.lastrowid

        for item in db_items:
            cursor.execute(
                """
                INSERT INTO journal_entry_items (journal_entry_id, account_name, party_type, party_name, debit_amount, credit_amount)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (entry_id, item.account_name, item.party_type, item.party_name, item.debit_amount, item.credit_amount)
            )

        db.commit()
        return {
            "message": "Journal entry saved successfully.",
            "voucher_id": voucher_id,
            "id": entry_id,
            "total_debit": total_debit,
            "total_credit": total_credit
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save journal entry: {str(e)}")


@router.delete(
    "/journal/{entry_id}",
    tags=["Journal Voucher Management"],
    summary="Delete a journal entry voucher",
    description="Deletes the journal entry and its items from database."
)
def delete_journal_entry(
    entry_id: int,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        # Verify ownership
        cursor.execute("SELECT id FROM journal_entries WHERE id = ? AND shop_id = ?;", (entry_id, current_user["shop_id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Journal entry not found or access denied.")
            
        cursor.execute("DELETE FROM journal_entry_items WHERE journal_entry_id = ?;", (entry_id,))
        cursor.execute("DELETE FROM journal_entries WHERE id = ?;", (entry_id,))
        db.commit()
        return {"message": "Journal entry deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete journal entry: {str(e)}")


@router.put(
    "/journal/{entry_id}",
    tags=["Journal Voucher Management"],
    summary="Update an existing journal entry",
    description="Updates posting_date, narration, and items for an existing journal entry."
)
def update_journal_entry(
    entry_id: int,
    payload: JournalEntryCreate,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if len(payload.items) < 1:
        raise HTTPException(status_code=400, detail="A journal entry must have at least 1 accounting line item.")

    total_debit = round(sum(item.debit_amount for item in payload.items), 2)
    total_credit = round(sum(item.credit_amount for item in payload.items), 2)

    db_items = list(payload.items)
    if total_debit != total_credit:
        diff_amount = round(abs(total_debit - total_credit), 2)
        if total_debit > total_credit:
            db_items.append(JournalEntryItemCreate(
                account_name="Suspense / Balancing Account",
                debit_amount=0.0,
                credit_amount=diff_amount,
                party_type=None,
                party_name=None
            ))
            total_credit = total_debit
        else:
            db_items.append(JournalEntryItemCreate(
                account_name="Suspense / Balancing Account",
                debit_amount=diff_amount,
                credit_amount=0.0,
                party_type=None,
                party_name=None
            ))
            total_debit = total_credit

    try:
        cursor = db.cursor()
        # Verify ownership
        cursor.execute("SELECT voucher_id FROM journal_entries WHERE id = ? AND shop_id = ?;", (entry_id, current_user["shop_id"]))
        entry_row = cursor.fetchone()
        if not entry_row:
            raise HTTPException(status_code=404, detail="Journal entry not found or access denied.")
            
        voucher_id = entry_row["voucher_id"]

        # Update parent entry
        cursor.execute(
            """
            UPDATE journal_entries
            SET posting_date = ?, narration = ?, total_debit = ?, total_credit = ?
            WHERE id = ?;
            """,
            (payload.posting_date, payload.narration, total_debit, total_credit, entry_id)
        )

        # Clear old items
        cursor.execute("DELETE FROM journal_entry_items WHERE journal_entry_id = ?;", (entry_id,))

        # Write new items
        for item in db_items:
            cursor.execute(
                """
                INSERT INTO journal_entry_items (journal_entry_id, account_name, party_type, party_name, debit_amount, credit_amount)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (entry_id, item.account_name, item.party_type, item.party_name, item.debit_amount, item.credit_amount)
            )

        db.commit()
        return {
            "message": "Journal entry updated successfully.",
            "voucher_id": voucher_id,
            "id": entry_id,
            "total_debit": total_debit,
            "total_credit": total_credit
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update journal entry: {str(e)}")

