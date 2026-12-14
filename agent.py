import datetime
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

from my_bot import SYSTEM

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

if not os.getenv("GEMINI_API_KEY"):
    raise ValueError("GEMINI_API_KEY לא נמצא בקובץ .env")

MODEL = "gemini-3.5-flash-lite"
PRICE_IN = 0.10    # $ per 1 million input tokens
PRICE_OUT = 0.40   # $ per 1 million output tokens
MAX_ROUNDS = 5

LESSONS = {
    1: {"topic": "Prompts, tokens and LLMs", "date": "2026-11-03", "homework_due": "2026-11-10"},
    2: {"topic": "LLM APIs", "date": "2026-11-10", "homework_due": "2026-11-17"},
    3: {"topic": "Function Calling", "date": "2026-11-17", "homework_due": "2026-11-24"},
    4: {"topic": "To be announced", "date": "2026-11-24", "homework_due": "2026-12-01"},
}

TASKS = [
    {"id": 1, "title": "לקרוא את דף העבודה של מפגש 2", "due_date": "2026-11-20", "done": True},
    {"id": 2, "title": "לכתוב את ה-SYSTEM של הבוט", "due_date": "2026-11-25", "done": False},
    {"id": 3, "title": "להכין שאלות למורה", "due_date": "2026-11-27", "done": False},
]


def get_today() -> str:
    """Returns today's date and weekday, for example 2026-11-17, Tuesday.
    Use it for any question about today, this week, or how many days are left."""
    return datetime.date.today().strftime("%Y-%m-%d, %A")


def get_lesson_info(lesson: int) -> dict:
    """Returns the topic, the date and the homework deadline of one course lesson.
    lesson is the lesson number: 1, 2, 3 or 4."""
    info = LESSONS.get(int(lesson))
    if info is None:
        return {"error": f"There is no lesson {lesson}. Lessons are 1 to {len(LESSONS)}."}
    return info


def get_tasks(only_open: bool) -> list:
    """Return the user's study tasks as a list of dicts with the keys:
    id, title, due_date (YYYY-MM-DD) and done (True/False).
    only_open=True returns only tasks that are not done yet.
    only_open=False returns all tasks, including completed ones."""
    if only_open:
        return [t for t in TASKS if not t["done"]]
    return TASKS


def add_task(title: str, due_date: str) -> dict:
    """Add a new study task to TASKS. due_date must be in YYYY-MM-DD format."""
    new_id = max((t["id"] for t in TASKS), default=0) + 1
    new_task = {
        "id": new_id,
        "title": title,
        "due_date": due_date,
        "done": False,
    }
    TASKS.append(new_task)
    return new_task


TOOLS = {
    "get_today": get_today,
    "get_lesson_info": get_lesson_info,
    "get_tasks": get_tasks,
    "add_task": add_task,
}


def run_tool(call):
    """The Agent runs one tool the LLM asked for, and never crashes on it."""
    func = TOOLS.get(call.name)
    if func is None:
        result = {"error": f"Unknown tool: {call.name}"}
    else:
        try:
            result = func(**call.args)
        except Exception as e:
            result = {"error": str(e)}
    return types.Part.from_function_response(name=call.name, response={"result": result})


http_options = types.HttpOptions(client_args={"verify": False})
client = genai.Client(http_options=http_options)
config = types.GenerateContentConfig(
    system_instruction=SYSTEM,
    tools=list(TOOLS.values()),
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)

total_cost = 0.0
last_calls = 0
last_turn_cost = 0.0


def call_llm(history):
    """One API call with the whole history. Also adds its cost to the total."""
    global total_cost
    r = client.models.generate_content(model=MODEL, contents=history, config=config)
    u = r.usage_metadata
    cost = (u.prompt_token_count or 0) * PRICE_IN / 1_000_000 \
        + (u.candidates_token_count or 0) * PRICE_OUT / 1_000_000
    total_cost += cost
    return r, cost


def ask(history: list, text: str) -> str:
    """Runs one full user turn (including tool calls) and returns the final text answer."""
    global last_calls, last_turn_cost
    turn_start = len(history)
    history.append({"role": "user", "parts": [{"text": text}]})

    try:
        r, turn_cost = call_llm(history)
        calls = 1

        rounds = 0
        while r.function_calls and rounds < MAX_ROUNDS:
            rounds += 1
            history.append(r.candidates[0].content)
            parts = [run_tool(call) for call in r.function_calls]
            history.append(types.Content(role="user", parts=parts))
            r, cost = call_llm(history)
            turn_cost += cost
            calls += 1
    except Exception as e:
        del history[turn_start:]
        raise e

    answer = r.text or "(empty answer)"
    history.append(
        r.candidates[0].content if r.candidates
        else {"role": "model", "parts": [{"text": answer}]}
    )

    last_calls = calls
    last_turn_cost = turn_cost
    return answer