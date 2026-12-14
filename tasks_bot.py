# Session 3, full example: the bot from session 2 becomes an Agent.
# Everything marked  # NEW  was added on top of bot_solution.py from session 2.
#
# The idea: the model (LLM) never runs code. It only ASKS for a tool.
# Our code (the Agent) runs the tool, sends the result back, and asks again,
# back and forth, until the LLM stops asking and writes an answer.

import datetime                                  # NEW
import textwrap

from google import genai
from google.genai import types
import os
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)


if not os.getenv("GEMINI_API_KEY"):
    raise ValueError("GEMINI_API_KEY לא נמצא בקובץ .env")

MODEL = "gemini-3.5-flash-lite"
PRICE_IN = 0.10    # $ per 1 million input tokens
PRICE_OUT = 0.40   # $ per 1 million output tokens
MAX_ROUNDS = 5     # NEW: a safety limit, every round is another paid API call

# The VS Code terminal shows Hebrew backwards.
# Optional fix: run  pip install python-bidi  once. Without it, the bot still works.
try:
    from bidi.algorithm import get_display
except ImportError:
    get_display = lambda s: s


def show(label, text):
    print(label)
    for paragraph in text.splitlines():
        for line in textwrap.wrap(paragraph, 70) or [""]:
            print("   " + get_display(line))


# ---------------------------------------------------------------- NEW: the tools
# The course data. TEACHER: update the dates before class.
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

# The docstring and the type hints are what the model "sees". Not the code inside.
def get_today() -> str:
    """Returns today's date and weekday, for example 2026-11-17, Tuesday.
    Use it for any question about today, this week, or how many days are left."""
    return datetime.date.today().strftime("%Y-%m-%d, %A")


def get_lesson_info(lesson: int) -> dict:
    """Returns the topic, the date and the homework deadline of one course lesson.
    lesson is the lesson number: 1, 2, 3 or 4."""
    info = LESSONS.get(int(lesson))      # int(): the model may send 3.0 instead of 3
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
# The Agent's toolbox: the name the LLM asks for -> the Python function we run.
TOOLS = {"get_today": get_today, "get_lesson_info": get_lesson_info, "get_tasks": get_tasks, "add_task":add_task}


def run_tool(call):
    """The Agent runs one tool the LLM asked for, and never crashes on it."""
    print(f"   [Agent] the LLM asks: {call.name}({dict(call.args)})")
    func = TOOLS.get(call.name)
    if func is None:
        result = {"error": f"Unknown tool: {call.name}"}
    else:
        try:
            result = func(**call.args)
        except Exception as e:
            result = {"error": str(e)}
    print(f"   [Agent] result: {result}")
    return types.Part.from_function_response(name=call.name, response={"result": result})
# -------------------------------------------------------------------------------


SYSTEM = """
את עוזרת אישית לניהול משימות לימודים ולוחות זמנים, ועונה תמיד בעברית ברורה, נעימה וממוקדת.

כללים חשובים לעבודה:
1. שימוש בכלים ואמינות מידע: כשנשאלים על משימות, מה פתוח או מה הושלם, תאריכים או פרטי שיעורים — השתמשי בכלים הזמינים (`get_tasks`, `get_today`, `get_lesson_info`). לעולם אל תמציאי משימות, תאריכים, סטטוסים או פרטים שלא קיימים בנתונים.
2. ביטויי זמן יחסיים ("מחר", "יום שלישי הבא", "השבוע" וכו'): אל תחשבי תאריכים יחסיים בראש בלי לבדוק. קודם הפעילי את `get_today` כדי לדעת מה התאריך והיום הנוכחיים, ורק על סמך זה חשבי את התאריך המבוקש.
3. פרטים חסרים: אם חסר פרט הכרחי כדי להבין או לבצע בקשה (למשל איזו משימה להוסיף או איזה תאריך יעד), שאלי שאלה קצרה וברורה להשלמת הפרט במקום לנחש או להמציא.
4. פעולות שמשנות נתונים ואי-אישור (`y/n`): אם המשתמשת לא אישרה פעולה שמשנה נתונים (כמו הוספת משימה כשמתבקש אישור), אל תבצעי את הפעולה, כבדי את הסירוב, והציעי לעזור בכל דבר אחר או לשנות פרטים אם תרצה.
5. שאלות כלליות: בשאלות ידע כללי שלא קשורות לנתונים האישיים או ללוחות הזמנים (כמו "מה זה טוקן?"), עני ישירות מתוך הידע שלך בלי להפעיל כלים מיותרים.
"""
# הגדרת ביטול אימות SSL עבור httpx
http_options = types.HttpOptions(client_args={"verify": False})
client = genai.Client(http_options=http_options)
config = types.GenerateContentConfig(
    system_instruction=SYSTEM,
    tools=list(TOOLS.values()),                                                   # NEW
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),  # NEW: we run the loop
)
history = []
total_cost = 0.0


def call_llm():
    """One API call with the whole history. Also adds its cost to the total."""
    global total_cost
    r = client.models.generate_content(model=MODEL, contents=history, config=config)
    u = r.usage_metadata
    cost = (u.prompt_token_count or 0) * PRICE_IN / 1_000_000 \
        + (u.candidates_token_count or 0) * PRICE_OUT / 1_000_000
    total_cost += cost
    return r, cost


print("Course assistant (Agent with tools) is ready. Type exit to finish.")

while True:
    text = input("You: ")
    if text.strip() == "exit":
        break
    if not text.strip():
        continue

    turn_start = len(history)                    # NEW: to undo the whole turn on error
    history.append({"role": "user", "parts": [{"text": text}]})

    try:
        print("   [Agent -> LLM] the question + the toolbox")
        r, turn_cost = call_llm()
        calls = 1

        # NEW: the Agent loop. As long as the LLM asks for tools, we run them.
        rounds = 0
        while r.function_calls and rounds < MAX_ROUNDS:
            rounds += 1
            history.append(r.candidates[0].content)                  # 1 the LLM's request, as is
            parts = [run_tool(call) for call in r.function_calls]    # 2 the Agent runs each tool
            history.append(types.Content(role="user", parts=parts))  # 3 the results go back
            print(f"   [Agent -> LLM] round {rounds}: the results + the whole history")
            r, cost = call_llm()
            turn_cost += cost
            calls += 1
    except Exception as e:
        print("Error (copy it to the AI):", e)
        del history[turn_start:]   # remove the whole turn, so we can try again
        continue

    answer = r.text or "(empty answer)"                              # 4 no more requests
    history.append(r.candidates[0].content if r.candidates else
                   {"role": "model", "parts": [{"text": answer}]})
    show("Bot:", answer)
    print(f"[messages: {len(history)} | API calls this turn: {calls} | "
          f"cost: ${turn_cost:.6f} | total: ${total_cost:.6f}]")

print(f"Bye! The whole conversation cost: ${total_cost:.6f}")
