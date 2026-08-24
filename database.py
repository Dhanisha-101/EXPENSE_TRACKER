import os
import sqlite3
from datetime import datetime, date, timedelta
import random

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db")

CREDIT_CATEGORIES = [
    "Salary",
    "Freelance & Consulting",
    "Investments & Dividends",
    "Business Revenue",
    "Gift & Allowance",
    "Refund / Cashback",
    "Rental Income",
    "Other Income",
]

DEBIT_CATEGORIES = [
    "Food & Dining",
    "Groceries & Essentials",
    "Housing & Rent",
    "Utilities & Bills",
    "Shopping & Electronics",
    "Transportation & Fuel",
    "Entertainment & Leisure",
    "Healthcare & Fitness",
    "Education & Books",
    "Travel & Holidays",
    "Personal Care",
    "Gifts & Donations",
    "Financial & Subscriptions",
    "Other Expense",
]

PAYMENT_METHODS = [
    "Bank Transfer",
    "Credit Card",
    "Debit Card",
    "UPI / Digital Wallet",
    "Cash",
    "Cheque / Other",
]


def get_db_connection():
    """Get a database connection with dict-like row access."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the SQLite database and create necessary tables."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            type TEXT NOT NULL CHECK(type IN ('credit', 'debit')),
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category)")
    conn.commit()
    conn.close()


def seed_sample_data(force=False):
    """Seed initial sample transactions for demonstration."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM transactions")
    count = cursor.fetchone()[0]

    if count > 0 and not force:
        conn.close()
        return False

    if force:
        cursor.execute("DELETE FROM transactions")

    today = date.today()
    sample_records = [
        # Recent Monthly Credits
        ("Monthly Salary", 4500.00, "credit", "Salary", (today - timedelta(days=22)).isoformat(), "Bank Transfer", "Monthly regular paycheck"),
        ("Freelance Web Design", 850.00, "credit", "Freelance & Consulting", (today - timedelta(days=12)).isoformat(), "UPI / Digital Wallet", "UI revamp client milestone"),
        ("Dividend Payout", 185.50, "credit", "Investments & Dividends", (today - timedelta(days=7)).isoformat(), "Bank Transfer", "Tech index quarterly distribution"),
        ("Birthday Gift", 100.00, "credit", "Gift & Allowance", (today - timedelta(days=2)).isoformat(), "UPI / Digital Wallet", "From family"),
        
        # Debits
        ("Apartment Monthly Rent", 1400.00, "debit", "Housing & Rent", (today - timedelta(days=20)).isoformat(), "Bank Transfer", "Rent for current month"),
        ("Supermarket Weekly Groceries", 164.20, "debit", "Groceries & Essentials", (today - timedelta(days=18)).isoformat(), "Credit Card", "Vegetables, dairy, and pantry items"),
        ("Electricity & Water Bill", 95.80, "debit", "Utilities & Bills", (today - timedelta(days=16)).isoformat(), "Debit Card", "City municipal utility"),
        ("Dinner at Bistro Italian", 68.50, "debit", "Food & Dining", (today - timedelta(days=14)).isoformat(), "Credit Card", "Dinner with team"),
        ("High-Speed Internet Fiber", 60.00, "debit", "Utilities & Bills", (today - timedelta(days=11)).isoformat(), "Bank Transfer", "Broadband subscription"),
        ("Gasoline / Fuel Refill", 55.00, "debit", "Transportation & Fuel", (today - timedelta(days=9)).isoformat(), "Debit Card", "Full tank refill"),
        ("Online Shopping - Headphones", 129.99, "debit", "Shopping & Electronics", (today - timedelta(days=6)).isoformat(), "Credit Card", "Noise cancelling headphones"),
        ("Pharmacy & Vitamins", 38.40, "debit", "Healthcare & Fitness", (today - timedelta(days=4)).isoformat(), "UPI / Digital Wallet", "Multivitamins & first aid"),
        ("Coffee & Snacks", 14.50, "debit", "Food & Dining", (today - timedelta(days=1)).isoformat(), "Cash", "Morning cafe latte"),
        ("Movie Tickets & Popcorn", 32.00, "debit", "Entertainment & Leisure", today.isoformat(), "Debit Card", "Weekend cinema show"),
    ]

    now_iso = datetime.now().isoformat()
    for title, amount, trans_type, category, trans_date, payment_method, notes in sample_records:
        cursor.execute("""
            INSERT INTO transactions (title, amount, type, category, date, payment_method, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (title, amount, trans_type, category, trans_date, payment_method, notes, now_iso))

    conn.commit()
    conn.close()
    return True
