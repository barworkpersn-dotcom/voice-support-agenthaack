from db import get_conn

REFUND_LIMIT = 1000

def check_order(order_id: str) -> dict:
    """Look up an order's item, status and delivery date by order id."""
    print("[TOOL] check_order", order_id)
    conn = get_conn()
    row = conn.execute(
        "SELECT order_id, item, amount, status, delivery_date FROM orders WHERE order_id=?",
        (order_id,)).fetchone()
    conn.close()
    if not row:
        return {"found": False}
    return {"found": True, "order_id": row[0], "item": row[1],
            "amount": row[2], "status": row[3], "delivery_date": row[4]}

def process_refund(order_id: str, reason: str) -> dict:
    """Refund an order. Amounts above the limit need supervisor approval."""
    print("[TOOL] process_refund", order_id, reason)
    conn = get_conn()
    row = conn.execute("SELECT amount, status FROM orders WHERE order_id=?",
                       (order_id,)).fetchone()
    if not row:
        conn.close()
        return {"done": False, "error": "order not found"}
    amount, status = row
    if status not in ("Delivered", "Delayed"):
        conn.close()
        return {"done": False, "error": f"refund not allowed while status is {status}"}
    if amount > REFUND_LIMIT:
        conn.execute("INSERT INTO refunds VALUES (?,?,?,?)",
                     (order_id, amount, reason, "Pending approval"))
        conn.commit()
        conn.close()
        return {"done": False, "needs_human_approval": True, "amount": amount}
    conn.execute("INSERT INTO refunds VALUES (?,?,?,?)",
                 (order_id, amount, reason, "Refunded"))
    conn.execute("UPDATE orders SET status='Refunded' WHERE order_id=?", (order_id,))
    conn.commit()
    conn.close()
    return {"done": True, "refunded_amount": amount}

def reschedule_delivery(order_id: str, new_date: str) -> dict:
    """Change the delivery date (YYYY-MM-DD) of an order that has not been delivered."""
    print("[TOOL] reschedule_delivery", order_id, new_date)
    conn = get_conn()
    row = conn.execute("SELECT status FROM orders WHERE order_id=?",
                       (order_id,)).fetchone()
    if not row:
        conn.close()
        return {"done": False, "error": "order not found"}
    if row[0] not in ("Shipped", "Out for delivery", "Delayed"):
        conn.close()
        return {"done": False, "error": f"cannot reschedule when status is {row[0]}"}
    conn.execute("UPDATE orders SET delivery_date=? WHERE order_id=?", (new_date, order_id))
    conn.commit()
    conn.close()
    return {"done": True, "new_date": new_date}

def escalate_to_human(reason: str) -> dict:
    """Hand the call to a human supervisor with a short reason."""
    print("[TOOL] escalate_to_human", reason)
    return {"escalated": True, "message": "A supervisor will take over."}