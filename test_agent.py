import textwrap
import agent
from agent import ask

try:
    from bidi.algorithm import get_display
except ImportError:
    get_display = lambda s: s


def show(label, text):
    print(label)
    for paragraph in text.splitlines():
        for line in textwrap.wrap(paragraph, 70) or [""]:
            print("   " + get_display(line))


history = []
print("Course assistant (Agent with tools) is ready. Type exit to finish.")

while True:
    text = input("You: ")
    if text.strip() == "exit":
        break
    if not text.strip():
        continue

    try:
        answer = ask(history, text)
    except Exception as e:
        print("Error (copy it to the AI):", e)
        continue

    show("Bot:", answer)
    print(f"[messages: {len(history)} | API calls this turn: {agent.last_calls} | "
          f"cost: ${agent.last_turn_cost:.6f} | total: ${agent.total_cost:.6f}]")

print(f"Bye! The whole conversation cost: ${agent.total_cost:.6f}")