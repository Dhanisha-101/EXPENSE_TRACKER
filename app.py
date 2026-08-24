import csv
import io
from datetime import datetime
from flask import Flask, request, jsonify, Response
from flask_cors import CORS
from database import (
    init_db,
    get_db_connection,
    seed_sample_data,
    CREDIT_CATEGORIES,
    DEBIT_CATEGORIES,
    PAYMENT_METHODS,
)

app = Flask(__name__)
# Enable CORS for all routes (supports development on localhost:5173 or other ports)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Ensure database is initialized on startup
init_db()
seed_sample_data(force=False)


def row_to_dict(row):
    """Convert SQLite Row to dictionary."""
    return {
        "id": row["id"],
        "title": row["title"],
        "amount": float(row["amount"]),
        "type": row["type"],
        "category": row["category"],
        "date": row["date"],
        "payment_method": row["payment_method"],
        "notes": row["notes"] or "",
        "created_at": row["created_at"],
    }


@app.route("/api/health", methods=["GET"])
def health_check():
    """Simple health check endpoint."""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


@app.route("/api/categories", methods=["GET"])
def get_categories():
    """Return available transaction categories and payment methods."""
    return jsonify({
        "credit_categories": CREDIT_CATEGORIES,
        "debit_categories": DEBIT_CATEGORIES,
        "payment_methods": PAYMENT_METHODS,
    })


@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    """
    List transactions with optional filtering, search, and sorting.
    Query parameters:
      - type: 'credit' | 'debit'
      - category: string
      - search: string (matches title or notes)
      - start_date: YYYY-MM-DD
      - end_date: YYYY-MM-DD
      - payment_method: string
      - sort_by: 'date' | 'amount' | 'title' (default: 'date')
      - order: 'asc' | 'desc' (default: 'desc')
      - limit: int
      - offset: int
    """
    trans_type = request.args.get("type")
    category = request.args.get("category")
    search = request.args.get("search")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    payment_method = request.args.get("payment_method")
    sort_by = request.args.get("sort_by", "date").lower()
    order = request.args.get("order", "desc").upper()
    limit = request.args.get("limit", type=int)
    offset = request.args.get("offset", default=0, type=int)

    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

    if trans_type and trans_type.lower() in ("credit", "debit"):
        query += " AND type = ?"
        params.append(trans_type.lower())

    if category:
        query += " AND category = ?"
        params.append(category)

    if payment_method:
        query += " AND payment_method = ?"
        params.append(payment_method)

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    if search:
        query += " AND (title LIKE ? OR notes LIKE ? OR category LIKE ?)"
        search_pattern = f"%{search.strip()}%"
        params.extend([search_pattern, search_pattern, search_pattern])

    # Validate sorting options
    valid_sort_cols = {"date": "date", "amount": "amount", "title": "title", "id": "id"}
    col = valid_sort_cols.get(sort_by, "date")
    direction = "ASC" if order == "ASC" else "DESC"

    query += f" ORDER BY {col} {direction}, id DESC"

    if limit is not None and limit > 0:
        query += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    transactions = [row_to_dict(r) for r in rows]
    return jsonify({
        "count": len(transactions),
        "transactions": transactions,
    })


@app.route("/api/transactions", methods=["POST"])
def create_transaction():
    """Create a new Credit or Debit transaction."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON request body"}), 400

    title = str(data.get("title", "")).strip()
    amount = data.get("amount")
    trans_type = str(data.get("type", "")).strip().lower()
    category = str(data.get("category", "")).strip()
    trans_date = str(data.get("date", "")).strip()
    payment_method = str(data.get("payment_method", "Other")).strip()
    notes = str(data.get("notes", "")).strip()

    if not title:
        return jsonify({"error": "Title is required"}), 400

    try:
        amount = float(amount)
        if amount <= 0:
            return jsonify({"error": "Amount must be a positive number"}), 400
    except (TypeError, ValueError):
        return jsonify({"error": "Amount must be a valid numeric value"}), 400

    if trans_type not in ("credit", "debit"):
        return jsonify({"error": "Type must be either 'credit' or 'debit'"}), 400

    if not category:
        category = "Other Income" if trans_type == "credit" else "Other Expense"

    if not trans_date:
        trans_date = datetime.now().strftime("%Y-%m-%d")
    else:
        try:
            datetime.strptime(trans_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Date must be in YYYY-MM-DD format"}), 400

    now_iso = datetime.now().isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO transactions (title, amount, type, category, date, payment_method, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (title, amount, trans_type, category, trans_date, payment_method, notes, now_iso))
    conn.commit()
    new_id = cursor.lastrowid

    cursor.execute("SELECT * FROM transactions WHERE id = ?", (new_id,))
    row = cursor.fetchone()
    conn.close()

    return jsonify(row_to_dict(row)), 201


@app.route("/api/transactions/<int:trans_id>", methods=["GET"])
def get_transaction(trans_id):
    """Retrieve a single transaction by ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE id = ?", (trans_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return jsonify({"error": "Transaction not found"}), 404

    return jsonify(row_to_dict(row))


@app.route("/api/transactions/<int:trans_id>", methods=["PUT"])
def update_transaction(trans_id):
    """Update an existing transaction."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON request body"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE id = ?", (trans_id,))
    existing = cursor.fetchone()

    if not existing:
        conn.close()
        return jsonify({"error": "Transaction not found"}), 404

    title = str(data.get("title", existing["title"])).strip()
    amount = data.get("amount", existing["amount"])
    trans_type = str(data.get("type", existing["type"])).strip().lower()
    category = str(data.get("category", existing["category"])).strip()
    trans_date = str(data.get("date", existing["date"])).strip()
    payment_method = str(data.get("payment_method", existing["payment_method"])).strip()
    notes = str(data.get("notes", existing["notes"] or "")).strip()

    if not title:
        conn.close()
        return jsonify({"error": "Title cannot be empty"}), 400

    try:
        amount = float(amount)
        if amount <= 0:
            conn.close()
            return jsonify({"error": "Amount must be greater than 0"}), 400
    except (TypeError, ValueError):
        conn.close()
        return jsonify({"error": "Amount must be a valid number"}), 400

    if trans_type not in ("credit", "debit"):
        conn.close()
        return jsonify({"error": "Type must be either 'credit' or 'debit'"}), 400

    try:
        datetime.strptime(trans_date, "%Y-%m-%d")
    except ValueError:
        conn.close()
        return jsonify({"error": "Date must be in YYYY-MM-DD format"}), 400

    cursor.execute("""
        UPDATE transactions
        SET title = ?, amount = ?, type = ?, category = ?, date = ?, payment_method = ?, notes = ?
        WHERE id = ?
    """, (title, amount, trans_type, category, trans_date, payment_method, notes, trans_id))
    conn.commit()

    cursor.execute("SELECT * FROM transactions WHERE id = ?", (trans_id,))
    updated_row = cursor.fetchone()
    conn.close()

    return jsonify(row_to_dict(updated_row))


@app.route("/api/transactions/<int:trans_id>", methods=["DELETE"])
def delete_transaction(trans_id):
    """Delete a transaction."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE id = ?", (trans_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        return jsonify({"error": "Transaction not found"}), 404

    cursor.execute("DELETE FROM transactions WHERE id = ?", (trans_id,))
    conn.commit()
    conn.close()

    return jsonify({"message": f"Transaction {trans_id} deleted successfully", "id": trans_id})


@app.route("/api/summary", methods=["GET"])
def get_summary():
    """
    Calculate financial metrics and analytics:
    - Total Credits (Income)
    - Total Debits (Expenses)
    - Net Balance (Credits - Debits)
    - Savings rate percentage
    - Category breakdowns for credits and debits
    - Monthly cash flow trends
    - Payment method breakdowns
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Total Credits
    cursor.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM transactions WHERE type = 'credit'")
    credit_row = cursor.fetchone()
    total_credit = float(credit_row[0])
    credit_count = int(credit_row[1])

    # Total Debits
    cursor.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM transactions WHERE type = 'debit'")
    debit_row = cursor.fetchone()
    total_debit = float(debit_row[0])
    debit_count = int(debit_row[1])

    net_balance = total_credit - total_debit
    savings_rate = round(((total_credit - total_debit) / total_credit * 100), 1) if total_credit > 0 else 0.0

    # Debit category breakdown
    cursor.execute("""
        SELECT category, COALESCE(SUM(amount), 0) as total, COUNT(*) as count
        FROM transactions
        WHERE type = 'debit'
        GROUP BY category
        ORDER BY total DESC
    """)
    debit_by_category = [
        {"category": r["category"], "amount": float(r["total"]), "count": r["count"], "percentage": round((float(r["total"]) / total_debit * 100), 1) if total_debit > 0 else 0}
        for r in cursor.fetchall()
    ]

    # Credit category breakdown
    cursor.execute("""
        SELECT category, COALESCE(SUM(amount), 0) as total, COUNT(*) as count
        FROM transactions
        WHERE type = 'credit'
        GROUP BY category
        ORDER BY total DESC
    """)
    credit_by_category = [
        {"category": r["category"], "amount": float(r["total"]), "count": r["count"], "percentage": round((float(r["total"]) / total_credit * 100), 1) if total_credit > 0 else 0}
        for r in cursor.fetchall()
    ]

    # Monthly Trend (last 12 months)
    cursor.execute("""
        SELECT 
            substr(date, 1, 7) as month,
            SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END) as credit,
            SUM(CASE WHEN type = 'debit' THEN amount ELSE 0 END) as debit
        FROM transactions
        GROUP BY month
        ORDER BY month ASC
    """)
    monthly_trends = [
        {
            "month": r["month"],
            "credit": float(r["credit"]),
            "debit": float(r["debit"]),
            "net": round(float(r["credit"]) - float(r["debit"]), 2),
        }
        for r in cursor.fetchall()
    ]

    # Payment method breakdown
    cursor.execute("""
        SELECT payment_method, COUNT(*) as count, SUM(amount) as total
        FROM transactions
        GROUP BY payment_method
        ORDER BY count DESC
    """)
    payment_methods_stats = [
        {"method": r["payment_method"], "count": r["count"], "total": float(r["total"])}
        for r in cursor.fetchall()
    ]

    conn.close()

    return jsonify({
        "total_credit": total_credit,
        "total_debit": total_debit,
        "net_balance": net_balance,
        "credit_count": credit_count,
        "debit_count": debit_count,
        "total_transactions": credit_count + debit_count,
        "savings_rate": savings_rate,
        "debit_by_category": debit_by_category,
        "credit_by_category": credit_by_category,
        "monthly_trends": monthly_trends,
        "payment_methods": payment_methods_stats,
    })


@app.route("/api/seed", methods=["POST"])
def seed_data():
    """Seed or reset sample data."""
    data = request.get_json() or {}
    force = data.get("force", True)
    seeded = seed_sample_data(force=force)
    return jsonify({
        "message": "Sample transactions successfully loaded" if seeded else "Database already populated",
        "seeded": seeded,
    })


@app.route("/api/export", methods=["GET"])
def export_csv():
    """Export transactions as a CSV file."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, amount, type, category, date, payment_method, notes, created_at FROM transactions ORDER BY date DESC, id DESC")
    rows = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Title", "Amount", "Type", "Category", "Date", "Payment Method", "Notes", "Created At"])

    for r in rows:
        writer.writerow([
            r["id"],
            r["title"],
            f"{r['amount']:.2f}",
            r["type"].upper(),
            r["category"],
            r["date"],
            r["payment_method"],
            r["notes"] or "",
            r["created_at"],
        ])

    csv_data = output.getvalue()
    filename = f"expense_tracker_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
