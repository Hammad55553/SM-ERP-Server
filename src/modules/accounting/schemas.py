from pydantic import BaseModel, Field
from typing import Optional

class InvoiceBase(BaseModel):
    invoice_number: str = Field(..., description="Unique alphanumeric identifier for the invoice", example="INV-2026-005")
    customer_name: str = Field(..., description="Legal name of the customer organization", example="Decent Autos")
    amount: float = Field(..., description="Total invoice amount in PKR", example=78000.00, gt=0)
    status: str = Field(..., description="Payment status of the invoice", example="Unpaid")
    date: str = Field(..., description="Billing date in ISO YYYY-MM-DD format", example="2026-07-15")

class InvoiceCreate(InvoiceBase):
    """Schema for creating a new invoice."""
    pass

class InvoiceResponse(InvoiceBase):
    """Schema for invoice details returned by the database."""
    id: int = Field(..., description="Unique auto-incrementing database ID")

    class Config:
        from_attributes = True

class PaymentBase(BaseModel):
    payment_number: str = Field(..., description="Unique alphanumeric identifier for the payment", example="PAY-2026-003")
    customer_name: str = Field(..., description="Legal name of the customer organization", example="Decent Autos")
    amount: float = Field(..., description="Total paid amount in PKR", example=35000.00, gt=0)
    method: str = Field(..., description="Mode of payment (Cash, Bank, Digital, Credit Card)", example="Cash")
    date: str = Field(..., description="Payment capture date in ISO YYYY-MM-DD format", example="2026-07-16")

class PaymentCreate(PaymentBase):
    """Schema for creating a new payment."""
    pass

class PaymentResponse(PaymentBase):
    """Schema for payment details returned by the database."""
    id: int = Field(..., description="Unique auto-incrementing database ID")

    class Config:
        from_attributes = True

class MetricResponse(BaseModel):
    """Schema representing business health metrics on the Nimbus overview dashboard."""
    today_sales: str = Field(..., description="Formatted string of total sales today", example="₨ 124,500.00")
    yesterday_sales: str = Field(..., description="Formatted string of total sales yesterday", example="₨ 98,200.00")
    active_customers: str = Field(..., description="Total count of customer accounts", example="4 Accounts")
    net_payable: str = Field(..., description="Formatted string of outstanding payables to suppliers", example="₨ 320,000.00")
    net_receivable: str = Field(..., description="Formatted string of outstanding receivables from customers", example="₨ 840,000.00")

# ── Journal Entry Schemas ──────────────────────────────────────────────────────

class JournalEntryItemCreate(BaseModel):
    account_name: str = Field(..., description="Account name (e.g. Cash, Bank, Sales Revenue)", example="Cash")
    party_type: Optional[str] = Field(None, description="Optional party type: Customer, Supplier", example="Customer")
    party_name: Optional[str] = Field(None, description="Optional party name", example="Decent Autos")
    debit_amount: float = Field(0.0, description="Debit amount for this entry line", ge=0)
    credit_amount: float = Field(0.0, description="Credit amount for this entry line", ge=0)

class JournalEntryCreate(BaseModel):
    posting_date: str = Field(..., description="Posting date in YYYY-MM-DD format", example="2026-07-17")
    narration: str = Field(..., description="Transaction description/narration", example="Monthly rental accrual")
    series: Optional[str] = Field(None, description="Voucher sequence series prefix (e.g. BM-JV-2026)")
    items: list[JournalEntryItemCreate] = Field(..., description="Accounting entry lines (minimum 2 rows)")

class JournalEntryItemResponse(JournalEntryItemCreate):
    id: int
    journal_entry_id: int
    class Config:
        from_attributes = True

class JournalEntryResponse(BaseModel):
    id: int
    voucher_id: str
    posting_date: str
    narration: str
    total_debit: float
    total_credit: float
    items: list[JournalEntryItemResponse] = []
    class Config:
        from_attributes = True

