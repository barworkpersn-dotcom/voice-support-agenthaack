import os
import datetime
import pandas as pd
from db import get_conn

today = datetime.date.today().isoformat()

conn = get_conn()
orders = pd.read_sql_query("SELECT * FROM orders", conn)
refunds = pd.read_sql_query("SELECT rowid AS id, * FROM refunds", conn)
try:
    escal = pd.read_sql_query("SELECT rowid AS id, * FROM escalations", conn)
except Exception:
    escal = pd.DataFrame(columns=["id", "created_at", "reason", "status"])
conn.close()

# Customer queries from the latest saved chat (transcript.txt)
queries = []
if os.path.exists("transcript.txt"):
    with open("transcript.txt", encoding="utf-8") as f:
        for line in f:
            if line.startswith("Customer:"):
                queries.append(line[len("Customer:"):].strip())


def classify(text):
    t = text.lower()
    if "manager" in t or "supervisor" in t:
        return "Manager request"
    if "refund" in t:
        return "Refund request"
    if "date" in t or "reschedule" in t or "deliver" in t:
        return "Delivery change"
    if "where" in t or "status" in t or "order" in t or "track" in t:
        return "Order status"
    return "Other"


qdf = pd.DataFrame({"Customer message": queries,
                    "Query type": [classify(q) for q in queries]})
by_type = (qdf["Query type"].value_counts().rename_axis("Query type")
           .reset_index(name="Count")) if len(qdf) else pd.DataFrame(columns=["Query type", "Count"])

refunded = refunds[refunds["status"] == "Refunded"] if len(refunds) else refunds
summary = pd.DataFrame({
    "Metric": ["Report date", "Customer messages in latest chat", "Refunds processed",
               "Total refunded (Rs.)", "Refunds pending approval", "Refunds rejected",
               "Escalations (total)", "Escalations waiting for supervisor"],
    "Value": [today, len(qdf), len(refunded),
              int(refunded["amount"].sum()) if len(refunded) else 0,
              int((refunds["status"] == "Pending approval").sum()) if len(refunds) else 0,
              int((refunds["status"] == "Rejected").sum()) if len(refunds) else 0,
              len(escal),
              int((escal["status"] == "Waiting for supervisor").sum()) if len(escal) else 0],
})

file = f"chat_report_{today}.xlsx"
with pd.ExcelWriter(file, engine="openpyxl") as xw:
    summary.to_excel(xw, sheet_name="Summary", index=False)
    by_type.to_excel(xw, sheet_name="Query types", index=False)
    qdf.to_excel(xw, sheet_name="Customer messages", index=False)
    refunds.to_excel(xw, sheet_name="Refunds", index=False)
    escal.to_excel(xw, sheet_name="Escalations", index=False)
    orders.to_excel(xw, sheet_name="Orders", index=False)
    for ws in xw.book.worksheets:
        for col in ws.columns:
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(width + 3, 60)

print("Report saved:", file)