"""Settings shared by both systems."""

from datetime import date

# The date both systems are told during evaluation, so that questions such as
# "last year" keep the same answer. The live demo uses the real date.
EVAL_TODAY = date(2024, 10, 1)

MODEL = "claude-haiku-5-5"

# USD per million tokens. These rates apply to prompts up to 100,000 tokens;
# longer prompts cost five times as much.
# Source: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-28)
INPUT_USD_PER_MTOK = 0.10
OUTPUT_USD_PER_MTOK = 0.50
