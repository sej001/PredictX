# ==========================================
# PREDICTX AI TOKEN BUDGET MANAGER
# ==========================================

# Model configuration

CONTEXT_WINDOW = 4096

SYSTEM_TOKEN_BUDGET = 512
QUESTION_TOKEN_BUDGET = 256
RESPONSE_TOKEN_BUDGET = 512
SAFETY_TOKEN_RESERVE = 256

MACHINE_CONTEXT_BUDGET = (
    CONTEXT_WINDOW
    - SYSTEM_TOKEN_BUDGET
    - QUESTION_TOKEN_BUDGET
    - RESPONSE_TOKEN_BUDGET
    - SAFETY_TOKEN_RESERVE
)


# ==========================================
# ESTIMATE TEXT SIZE
# ==========================================

def estimate_tokens(text):

    if not isinstance(text, str):
        raise ValueError("Input must be a string.")

    characters = len(text)

    utf8_bytes = len(
        text.encode("utf-8")
    )

    estimated_tokens = (characters + 3) // 4

    return {
        "characters": characters,
        "utf8_bytes": utf8_bytes,
        "estimated_tokens": estimated_tokens,
        "conservative_token_estimate": utf8_bytes
    }


# ==========================================
# ANALYZE MACHINE CONTEXT BUDGET
# ==========================================

def analyze_context_budget(formatted_text):

    metrics = estimate_tokens(formatted_text)

    estimated = metrics["estimated_tokens"]

    conservative = metrics[
        "conservative_token_estimate"
    ]

    budget = MACHINE_CONTEXT_BUDGET

    return {
        "context_window": CONTEXT_WINDOW,

        "context_budget": budget,

        "characters": metrics["characters"],

        "utf8_bytes": metrics["utf8_bytes"],

        "estimated_tokens": estimated,

        "conservative_token_estimate": conservative,

        "estimated_usage_percent": round(
            estimated / budget * 100, 2
        ),

        "estimated_remaining_tokens": (
            budget - estimated
        ),

        "estimated_within_budget": (
            estimated <= budget
        ),

        "conservative_within_budget": (
            conservative <= budget
        ),

        "requires_further_validation": (
            conservative > budget
        )
    }
# ==========================================
# COMPLETE PROMPT BUDGET CHECK
# ==========================================

def validate_prompt_budget(
    system_prompt,
    user_message
):

    system_metrics = estimate_tokens(
        system_prompt
    )

    user_metrics = estimate_tokens(
        user_message
    )

    estimated_prompt_tokens = (
        system_metrics["estimated_tokens"]
        + user_metrics["estimated_tokens"]
    )

    conservative_prompt_tokens = (
        system_metrics["utf8_bytes"]
        + user_metrics["utf8_bytes"]
    )

    available_prompt_budget = (
        CONTEXT_WINDOW
        - RESPONSE_TOKEN_BUDGET
        - SAFETY_TOKEN_RESERVE
    )

    conservative_passed = (
        conservative_prompt_tokens
        <= available_prompt_budget
    )

    return {
        "context_window": CONTEXT_WINDOW,

        "available_prompt_budget":
            available_prompt_budget,

        "estimated_prompt_tokens":
            estimated_prompt_tokens,

        "conservative_prompt_tokens":
            conservative_prompt_tokens,

        "response_token_reserve":
            RESPONSE_TOKEN_BUDGET,

        "safety_token_reserve":
            SAFETY_TOKEN_RESERVE,

        "allowed": conservative_passed,

        "requires_reduction":
            not conservative_passed,

        "validation_method":
            "conservative_utf8_screening"
    }