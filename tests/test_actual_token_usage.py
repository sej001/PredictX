from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.context_formatter import (
    format_ai_context
)

from src.assistant.token_manager import (
    analyze_context_budget
)

from src.assistant.llm_client import (
    generate_ai_response
)


def main():

    questions = [
        "Why was reading #46 flagged?",

        "What is the current machine status?",

        "What are the historical machine trends?",

        (
            "Give me the current machine status, "
            "machine health summary, recent alerts, "
            "historical trends, local SHAP explanation "
            "and global SHAP feature importance."
        )
    ]

    system_prompt = (
        "Answer using the provided machine context. "
        "Keep numerical values accurate. "
        "Distinguish individual readings from historical "
        "statistics and global model importance. "
        "Do not invent missing information."
    )

    context_window = 4096
    response_reserve = 512
    safety_reserve = 256

    target_prompt_budget = (
        context_window
        - response_reserve
        - safety_reserve
    )

    print("=" * 60)
    print("PREDICTX ACTUAL TOKEN USAGE TEST")
    print("=" * 60)

    for index, question in enumerate(
        questions,
        start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("=" * 60)

        print("Question:", question)

        context = prepare_ai_context(
            question=question,
            machine_id="MACHINE-001"
        )

        formatted = format_ai_context(context)

        if not formatted["available"]:

            print("Context unavailable.")
            continue

        formatted_text = formatted["formatted_text"]

        budget = analyze_context_budget(
            formatted_text
        )

        user_message = (
            f"MACHINE CONTEXT:\n"
            f"{formatted_text}\n\n"
            f"CUSTOMER QUESTION:\n"
            f"{question}"
        )

        print("\nSelected contexts:",
              context["context_types"])

        print("Context characters:",
              budget["characters"])

        print("Estimated context tokens:",
              budget["estimated_tokens"])

        print("Conservative context estimate:",
              budget["conservative_token_estimate"])

        print("\nGenerating AI response...")

        result = generate_ai_response(
            user_message=user_message,
            system_prompt=system_prompt
        )

        print("\nSuccess:", result["success"])

        if not result["success"]:

            print("Error:", result.get("error"))
            continue

        prompt_tokens = result.get("prompt_tokens")
        generated_tokens = result.get("generated_tokens")

        print("\nACTUAL TOKEN METRICS")

        print("Reported prompt tokens:",
              prompt_tokens)

        print("Generated tokens:",
              generated_tokens)

        print("Total tokens:",
              result.get("total_tokens"))

        print("Response time:",
              result.get("response_time"))

        print("Finish reason:",
              result.get("finish_reason"))

        if prompt_tokens is not None:

            remaining = context_window - prompt_tokens

            print("Remaining context capacity:",
                  remaining)

            print(
                "Within target prompt budget:",
                prompt_tokens <= target_prompt_budget
            )

            print(
                "Response reserve available:",
                remaining >= response_reserve
            )

            print(
                "Prompt window usage:",
                f"{prompt_tokens / context_window * 100:.2f}%"
            )

        print("\nAI RESPONSE:\n")
        print(result["response"])


if __name__ == "__main__":
    main()