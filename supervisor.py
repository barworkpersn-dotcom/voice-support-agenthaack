import os
import pandas as pd
import streamlit as st
from db import get_conn, init_db

init_db()
st.set_page_config(page_title="Supervisor Console", layout="wide")


def setup():
    conn = get_conn()
    conn.execute("CREATE TABLE IF NOT EXISTS escalations "
                 "(created_at TEXT, reason TEXT, status TEXT)")
    conn.commit()
    conn.close()


def fetch(sql, params=()):
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def approve_refund(rid, order_id):
    conn = get_conn()
    conn.execute("UPDATE refunds SET status='Refunded' WHERE rowid=?", (rid,))
    conn.execute("UPDATE refunds SET status='Duplicate request' "
                 "WHERE order_id=? AND status='Pending approval' AND rowid<>?",
                 (order_id, rid))
    conn.execute("UPDATE orders SET status='Refunded' WHERE order_id=?", (order_id,))
    conn.commit()
    conn.close()


def reject_refund(rid):
    conn = get_conn()
    conn.execute("UPDATE refunds SET status='Rejected' WHERE rowid=?", (rid,))
    conn.commit()
    conn.close()


def handle_escalation(rid):
    conn = get_conn()
    conn.execute("UPDATE escalations SET status='Handled by supervisor' WHERE rowid=?", (rid,))
    conn.commit()
    conn.close()


setup()
st.title("Supervisor Console")
st.caption("Approve refunds and take over escalated calls")


@st.fragment(run_every=3)
def console():
    pending = fetch(
        "SELECT r.rowid, r.order_id, o.customer, o.item, r.amount, r.reason "
        "FROM refunds r LEFT JOIN orders o ON o.order_id = r.order_id "
        "WHERE r.status='Pending approval'")
    escal = fetch("SELECT rowid, created_at, reason FROM escalations "
                  "WHERE status='Waiting for supervisor'")

    c1, c2 = st.columns(2)
    c1.metric("Refunds awaiting approval", len(pending))
    c2.metric("Calls waiting for a supervisor", len(escal))

    st.subheader("Refund approvals")
    if not pending:
        st.info("No refunds waiting for approval.")
    for rid, order_id, customer, item, amount, reason in pending:
        with st.container(border=True):
            a, b, c = st.columns([4, 1, 1])
            a.markdown(f"**Order {order_id}** | {customer} | {item}  \n"
                       f"Amount: Rs. {amount}  \nReason: {reason}")
            b.button("Approve", key=f"ap{rid}", type="primary",
                     on_click=approve_refund, args=(rid, order_id))
            c.button("Reject", key=f"rj{rid}",
                     on_click=reject_refund, args=(rid,))

    st.subheader("Escalated calls")
    if not escal:
        st.info("No calls waiting.")
    for rid, created, reason in escal:
        with st.container(border=True):
            a, b = st.columns([5, 1])
            a.markdown(f"**{created}**  \nReason: {reason}")
            b.button("Mark handled", key=f"es{rid}",
                     on_click=handle_escalation, args=(rid,))

    st.subheader("Records")
    conn = get_conn()
    t1, t2, t3 = st.tabs(["Orders", "Refunds", "Escalations"])
    t1.dataframe(pd.read_sql_query("SELECT * FROM orders", conn), hide_index=True)
    t2.dataframe(pd.read_sql_query("SELECT rowid AS id, * FROM refunds", conn), hide_index=True)
    t3.dataframe(pd.read_sql_query("SELECT rowid AS id, * FROM escalations", conn), hide_index=True)
    conn.close()

    if os.path.exists("transcript.txt"):
        with st.expander("Latest call transcript"):
            st.text(open("transcript.txt", encoding="utf-8").read())


console()