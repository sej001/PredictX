from pprint import pprint

from src.assistant.intent_engine import detect_intent


questions = [
    "Hey, how are you?",
    "Thank you for helping me.",
    "What can you do?",
    "Is everything okay with my machine?",
    "Are there any unusual readings?",
    "How has my machine performed over time?",
    "Why was reading #46 flagged?",
    "Which feature influences predictions the most?",
    "Give me the current status and recent alerts.",
    "Can you explain that again?",
    "Who won the World Cup?"
]


for index, question in enumerate(questions, start=1):

    print("=" * 60)
    print(f"TEST {index}")
    print(f"Question: {question}")
    print("=" * 60)

    result = detect_intent(question)

    pprint(result)

    print()