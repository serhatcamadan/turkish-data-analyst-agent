"""Send one message to the model and print the answer, tokens, cost and latency."""

import os
import sys
import time

import anthropic
from dotenv import load_dotenv

from config import INPUT_USD_PER_MTOK, MODEL, OUTPUT_USD_PER_MTOK

# override=True: the key in .env wins over one already exported in the shell.
load_dotenv(override=True)
if not os.environ.get("ANTHROPIC_API_KEY"):
    sys.exit("ANTHROPIC_API_KEY is missing from .env")

# max_retries=0: running this script makes at most one API call.
client = anthropic.Anthropic(max_retries=0)

start = time.perf_counter()
response = client.messages.create(
    model=MODEL,
    max_tokens=1024,
    messages=[{"role": "user", "content": "Kendini tek cümleyle tanıt."}],
)
seconds = time.perf_counter() - start

usage = response.usage
cost = (
    usage.input_tokens * INPUT_USD_PER_MTOK
    + usage.output_tokens * OUTPUT_USD_PER_MTOK
) / 1_000_000

print("".join(block.text for block in response.content if block.type == "text"))
print(f"stop_reason: {response.stop_reason}")
print(f"tokens: {usage.input_tokens} input, {usage.output_tokens} output")
print(f"cost: ${cost:.6f}")
print(f"latency: {seconds:.2f}s")
