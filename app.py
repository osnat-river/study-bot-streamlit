import streamlit as st
import agent

BOT_NAME = "אלוף העולם"
BOT_EMOJI = "🏆"
USER_EMOJI = "🙋‍♀️"
SUBTITLE = "עוזר אישי חכם לניהול משימות לימודים, לוחות זמנים ומפגשי הקורס"
WELCOME = "היי! אני **אלוף העולם** 🏆 — במה אפשר לעזור לך היום עם המשימות, התאריכים או מפגשי הקורס?"
EXAMPLES = [
    "מה הנושא של מפגש 3?",
    "אילו משימות פתוחות יש לי?",
    "איזה יום היום וכמה ימים עד מפגש 4?",
    "מה זה טוקן?",
]

st.set_page_config(
    page_title=BOT_NAME,
    page_icon=BOT_EMOJI,
    layout="wide",
)

# עיצוב מותאם למסך הבוט
st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(180deg, #f8faff 0%, #eef3ff 100%);
        }
        .hero-card {
            background: #ffffff;
            border: 1px solid #dce6ff;
            border-radius: 16px;
            padding: 18px 22px;
            margin-bottom: 16px;
            box-shadow: 0 4px 14px rgba(30, 58, 138, 0.06);
        }
        .hero-title {
            font-size: 1.9rem;
            font-weight: 800;
            color: #1e3a8a;
            margin: 0 0 4px 0;
        }
        .hero-sub {
            color: #475569;
            margin: 0;
            font-size: 1rem;
        }
        [data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #e2e8f0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# אתחול היסטוריית שיחה והודעות תצוגה ב-session_state
if "gemini_history" not in st.session_state:
    st.session_state.gemini_history = []

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": WELCOME}
    ]

# סרגל צד עם לוח מפגשים, משימות ושאלות לדוגמה
with st.sidebar:
    st.markdown(f"### {BOT_EMOJI} {BOT_NAME}")
    st.caption("לוח מפגשים ומשימות מהקורס")

    with st.expander("📅 מפגשי הקורס", expanded=True):
        for num, info in agent.LESSONS.items():
            st.markdown(
                f"**מפגש {num}:** {info['topic']}  \n"
                f"תאריך: `{info['date']}` | הגשה: `{info['homework_due']}`"
            )

    with st.expander("✅ משימות לימודים", expanded=True):
        for task in agent.TASKS:
            status_icon = "✔️" if task["done"] else "⏳"
            st.markdown(
                f"{status_icon} **{task['title']}**  \n"
                f"יעד: `{task['due_date']}`"
            )

    st.markdown("---")
    st.markdown("**שאלות מהירות לניסיון:**")
    selected_example = None
    for idx, ex in enumerate(EXAMPLES):
        if st.button(ex, key=f"ex_{idx}", use_container_width=True):
            selected_example = ex

    if st.button("🗑️ נקה שיחה", use_container_width=True):
        st.session_state.gemini_history = []
        st.session_state.messages = [{"role": "assistant", "content": WELCOME}]
        st.rerun()

# כותרת ראשית מעוצבת
st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-title">{BOT_EMOJI} {BOT_NAME}</div>
        <div class="hero-sub">{SUBTITLE}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# הצגת היסטוריית ההודעות על המסך
for msg in st.session_state.messages:
    avatar = BOT_EMOJI if msg["role"] == "assistant" else USER_EMOJI
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

# קלט מהמשתמש (תיבת צ'אט או לחיצה על כפתור דוגמה)
prompt = st.chat_input("כתבי כאן שאלה או בקשה לאלוף העולם...")
if selected_example:
    prompt = selected_example

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar=USER_EMOJI):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar=BOT_EMOJI):
        try:
            with st.status("אלוף העולם חושב ובודק כלים...", expanded=False) as status:
                reply = agent.ask(st.session_state.gemini_history, prompt)
                status.update(label="התשובה מוכנה!", state="complete")

            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})

            st.caption(
                f"קריאות API בתור: {agent.last_calls} | "
                f"עלות תור: ${agent.last_turn_cost:.6f} | "
                f"סה\"כ עלות: ${agent.total_cost:.6f}"
            )
        except Exception as e:
            st.error(f"אירעה שגיאה בהפעלת הבוט: {e}")