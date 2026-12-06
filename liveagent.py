import asyncio
import datetime
import os
import sounddevice as sd
from google import genai
from google.genai import types
from db import init_db
import tools

init_db()

# Optional: choose audio devices by number (see: python -m sounddevice)
INPUT_DEVICE = int(os.environ["MIC_DEVICE"]) if os.environ.get("MIC_DEVICE") else None
OUTPUT_DEVICE = int(os.environ["SPEAKER_DEVICE"]) if os.environ.get("SPEAKER_DEVICE") else None

client = genai.Client(
    vertexai=True,
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
)
MODEL = "gemini-live-2.5-flash"
IN_RATE, OUT_RATE = 16000, 24000

policy = open("policy.txt", encoding="utf-8").read()

def decl(name, description, props, required):
    return {
        "name": name,
        "description": description,
        "parameters": {
            "type": "OBJECT",
            "properties": {k: {"type": "STRING", "description": v} for k, v in props.items()},
            "required": required,
        },
    }

declarations = [
    decl("check_order", "Look up an order's item, status and delivery date.",
         {"order_id": "The order id, for example 1042"}, ["order_id"]),
    decl("process_refund", "Refund an order. Large refunds need supervisor approval.",
         {"order_id": "The order id", "reason": "Short reason for the refund"},
         ["order_id", "reason"]),
    decl("reschedule_delivery", "Change the delivery date of an order not yet delivered.",
         {"order_id": "The order id", "new_date": "New delivery date as YYYY-MM-DD"},
         ["order_id", "new_date"]),
    decl("escalate_to_human", "Hand the call to a human supervisor.",
         {"reason": "Why the call is being escalated"}, ["reason"]),
]
TOOL_FUNCS = {
    "check_order": tools.check_order,
    "process_refund": tools.process_refund,
    "reschedule_delivery": tools.reschedule_delivery,
    "escalate_to_human": tools.escalate_to_human,
}

config = {
    "response_modalities": ["AUDIO"],
    "input_audio_transcription": {},
    "output_audio_transcription": {},
    "system_instruction": (
        "You are a polite customer support agent for an online shop, on a live "
        "voice call. Speak in short, natural sentences. Today's date is "
        + datetime.date.today().isoformat()
        + ". Follow this policy strictly:\n\n" + policy
    ),
    "tools": [{"function_declarations": declarations}],
}

async def main():
    loop = asyncio.get_running_loop()
    mic_q, play_q = asyncio.Queue(), asyncio.Queue()
    transcript = []

    def mic_callback(indata, frames, time_info, status):
        loop.call_soon_threadsafe(mic_q.put_nowait, bytes(indata))

    async with client.aio.live.connect(model=MODEL, config=config) as session:
        print("Call connected. Speak now. Press Ctrl+C to end the call.")

        async def send_mic():
            while True:
                data = await mic_q.get()
                await session.send_realtime_input(
                    audio=types.Blob(data=data, mime_type="audio/pcm;rate=16000"))

        async def receive():
            user_buf, agent_buf = [], []

            def flush():
                if user_buf:
                    line = "".join(user_buf).strip()
                    if line:
                        print("You:", line)
                        transcript.append("Customer: " + line)
                    user_buf.clear()
                if agent_buf:
                    line = "".join(agent_buf).strip()
                    if line:
                        print("Agent:", line)
                        transcript.append("Agent: " + line)
                    agent_buf.clear()

            while True:
                async for response in session.receive():
                    if response.tool_call:
                        results = []
                        for fc in response.tool_call.function_calls:
                            func = TOOL_FUNCS.get(fc.name)
                            try:
                                result = func(**dict(fc.args)) if func else {"error": "unknown tool"}
                            except Exception as e:
                                result = {"error": str(e)}
                            results.append(types.FunctionResponse(
                                id=fc.id, name=fc.name, response={"result": result}))
                        await session.send_tool_response(function_responses=results)
                    if response.data:
                        play_q.put_nowait(response.data)
                    content = response.server_content
                    if content:
                        if content.input_transcription and content.input_transcription.text:
                            user_buf.append(content.input_transcription.text)
                        if content.output_transcription and content.output_transcription.text:
                            agent_buf.append(content.output_transcription.text)
                        if content.interrupted:
                            while not play_q.empty():
                                play_q.get_nowait()
                            flush()
                        if content.turn_complete:
                            flush()

        async def play():
            with sd.RawOutputStream(samplerate=OUT_RATE, channels=1, dtype="int16",
                                    device=OUTPUT_DEVICE) as out:
                while True:
                    data = await play_q.get()
                    await asyncio.to_thread(out.write, data)

        try:
            with sd.RawInputStream(samplerate=IN_RATE, channels=1, dtype="int16",
                                   blocksize=1024, device=INPUT_DEVICE,
                                   callback=mic_callback):
                await session.send_realtime_input(
                    text="A customer has just called. Greet them briefly and ask how you can help.")
                await asyncio.gather(send_mic(), receive(), play())
        finally:
            with open("transcript.txt", "w", encoding="utf-8") as f:
                f.write("\n".join(transcript))
            print("Call ended. Transcript saved to transcript.txt")

try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass