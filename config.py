"""Settings shared by both systems."""

from datetime import date

# The date both systems are told during evaluation, so that questions such as
# "last year" keep the same answer. The live demo uses the real date.
EVAL_TODAY = date(2024, 10, 1)

MODEL = "claude-haiku-5-5"
# Set explicitly for both systems, although it is also the model's default.
EFFORT = "medium"
# Per response. Thinking counts against it, so it is far above the answer's size.
MAX_TOKENS = 16_000

# How a question can end.
STATUSES = ("answer", "not_in_data", "scope_warning")

# USD per million tokens. These rates apply to prompts up to 100,000 tokens;
# longer prompts cost five times as much.
# Source: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-28)
INPUT_USD_PER_MTOK = 0.10
OUTPUT_USD_PER_MTOK = 0.50
