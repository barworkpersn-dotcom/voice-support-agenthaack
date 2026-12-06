# voice-support-agenthaack
Voice support agent built with Google Gemini
# Voice Support Agent (Gemini)

A customer-support agent for an online shop, built with Python and Google Gemini.
A customer asks for something, the agent understands it, uses real tools on a
database, and sends risky actions to a human supervisor.

## What it does
- Checks order status, processes refunds, reschedules deliveries
- Business rules are enforced in code: refunds above Rs. 1000 need supervisor approval,
  and refunds or date changes are allowed only for valid order statuses
- Escalates manager requests to a human
- Supervisor console (Streamlit) to approve or reject refunds and handle escalations

## Files
- agent.py: text agent (Gemini API)
- live_agent.py: voice agent (Gemini Live API on Google Cloud / Vertex AI)
- tools.py, db.py, policy.txt: tools, database setup, company policy
- supervisor.py: supervisor console
- report.py: Excel report of chats

## Run
1. pip install -r requirements.txt
2. Set GEMINI_API_KEY, then: python agent.py
3. In another terminal: streamlit run supervisor.py

## Status
- Text agent, tools, database and supervisor console: working
- Voice layer: built and tested on the Gemini Live API; the final voice demo is
  pending because the Google Cloud billing account is under verification
- Hinglish/Tanglish and noise handling: not yet verified

All data is made up. No real customer data is used. Add your own keys; none are included.
