import os
import time
from google import genai
from google.genai import types
from db import init_db
from tools import check_order, process_refund, reschedule_delivery, escalate_to_human

# Make sure this program uses the AI Studio key and never Google Cloud
for name in ("GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION"):
    os.environ.pop(name, None)

init_db()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], vertexai=False)
policy = open("policy.txt", encoding="utf-8").read()

MODELS = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
config = types.GenerateContentConfig(
    system_instruction="You are a polite customer support agent for an online shop. "
                       "Follow this policy strictly.\n\nPOLICY:\n" + policy,
    tools=[check_order, process_refund, reschedule_delivery, escalate_to_human],
)

model_index = 0
chat = client.chats.create(model=MODELS[model_index], config=config)


def send(message):
    """Send a message, retrying and switching model if the service is busy."""
    global chat, model_index
    for _ in range(len(MODELS)):
        for attempt in range(2):
            try:
                return chat.send_message(message)
            except Exception as e:
                print("(model busy, retrying...)", str(e)[:60])
                time.sleep(3)
        history = chat.get_history()
        model_index = (model_index + 1) % len(MODELS)
        print("(switching to", MODELS[model_index] + ")")
        chat = client.chats.create(model=MODELS[model_index], config=config, history=history)
    return None


transcript = []
print("Support agent ready. Type quit to stop.")
while True:
    msg = input("Customer: ")
    if msg.strip().lower() in ("quit", "exit"):
        break
    reply = send(msg)
    if reply is None:
        print("Agent: Sorry, the service is busy. Please try again.")
        continue
    print("Agent:", reply.text)
    transcript.append(f"Customer: {msg}")
    transcript.append(f"Agent: {reply.text}")

open("transcript.txt", "w", encoding="utf-8").write("\n".join(transcript))
print("Transcript saved to transcript.txt")