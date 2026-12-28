"""What both systems need around an API call."""

import anthropic

from config import INPUT_USD_PER_MTOK, OUTPUT_USD_PER_MTOK


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * INPUT_USD_PER_MTOK + output_tokens * OUTPUT_USD_PER_MTOK) / 1_000_000


def is_retryable(error: Exception) -> bool:
    """True for connection, server and rate limit errors: the question is run again.

    Anything the model produced counts as its answer, however bad.
    """
    # APITimeoutError is a kind of APIConnectionError.
    if isinstance(error, (anthropic.APIConnectionError, anthropic.RateLimitError)):
        return True
    return isinstance(error, anthropic.APIStatusError) and error.status_code >= 500
