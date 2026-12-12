import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime
from io import BytesIO
import random
from ai_engine import recommend_difficulty, get_difficulty_name

st.set_page_config(
    page_title="AI Smart Quiz Game",
    page_icon="🧠",
    layout="centered"
)

# -------------------- File paths --------------------
BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "questions.csv"
HISTORY_FILE = BASE_DIR / "data" / "user_history.csv"
SUBJECT_HISTORY_FILE = BASE_DIR / "data" / "subject_performance_history.csv"
GAMIFICATION_FILE = BASE_DIR / "data" / "gamification_history.csv"
DAILY_STREAK_FILE = BASE_DIR / "data" / "daily_streak_history.csv"

SUBJECTS = ["Python", "AI", "Machine Learning"]
LEVEL_NAMES = {1: "Easy", 2: "Medium", 3: "Hard"}

# -------------------- Load and validate questions --------------------
@st.cache_data
def load_questions():
    df = pd.read_csv(DATA_FILE)

    required_columns = [
        "Question_ID", "Question_Text", "Option_A", "Option_B",
        "Option_C", "Option_D", "Correct_Option", "Difficulty",
        "Hint", "Subject"
    ]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            "Missing CSV columns: " + ", ".join(missing)
            + ". Make sure questions.csv includes the Subject column."
        )

    df["Correct_Option"] = (
        df["Correct_Option"].astype(str).str.strip().str.upper()
    )
    df["Difficulty"] = pd.to_numeric(
        df["Difficulty"], errors="raise"
    ).astype(int)
    df["Subject"] = df["Subject"].astype(str).str.strip()

    if not df["Correct_Option"].isin(["A", "B", "C", "D"]).all():
        raise ValueError("Correct_Option must contain A, B, C, or D.")
    if not df["Difficulty"].isin([1, 2, 3]).all():
        raise ValueError("Difficulty must be 1, 2, or 3.")
    if df["Subject"].isna().any() or (df["Subject"] == "").any():
        raise ValueError("Every question must have a Subject.")
    if df["Question_ID"].duplicated().any():
        raise ValueError("Question_ID values must be unique.")

    df = df.reset_index(drop=True)

    # Spread correct answers evenly across A, B, C and D.
    letters = ["A", "B", "C", "D"]
    targets = (letters * (len(df) // 4 + 1))[:len(df)]
    random.Random(42).shuffle(targets)
    for row, target in enumerate(targets):
        current = df.at[row, "Correct_Option"]
        correct_text = df.at[row, f"Option_{current}"]
        df.at[row, f"Option_{current}"] = df.at[row, f"Option_{target}"]
        df.at[row, f"Option_{target}"] = correct_text
        df.at[row, "Correct_Option"] = target

    return df


def get_latest_recommended_difficulty():
    if HISTORY_FILE.exists():
        try:
            history = pd.read_csv(HISTORY_FILE)
            if "Recommended_Difficulty" in history.columns:
                levels = pd.to_numeric(
                    history["Recommended_Difficulty"], errors="coerce"
                ).dropna()
                if not levels.empty:
                    level = int(levels.iloc[-1])
                    if level in [1, 2, 3]:
                        return level
        except Exception:
            pass
    return 1


def choose_question_index(questions, remaining_indices, target_level):
    if not remaining_indices:
        return None
    remaining = questions.loc[remaining_indices]
    exact = remaining[remaining["Difficulty"] == target_level]
    if not exact.empty:
        return int(exact.index[0])
    available = remaining["Difficulty"].drop_duplicates().tolist()
    nearest = min(available, key=lambda level: abs(int(level) - target_level))
    return int(remaining[remaining["Difficulty"] == nearest].index[0])


def save_quiz_history(total, score, percentage, average_response_time, recommended_level, mode):
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    attempt = pd.DataFrame([{
        "Timestamp": datetime.now().isoformat(timespec="seconds"),
        "Quiz_Mode": mode,
        "Total_Questions": total,
        "Correct_Answers": score,
        "Accuracy_Percent": round(percentage, 2),
        "Average_Response_Time_Sec": round(average_response_time, 2),
        "Recommended_Difficulty": recommended_level,
        "Recommended_Difficulty_Name": get_difficulty_name(recommended_level)
    }])

    if HISTORY_FILE.exists():
        try:
            old = pd.read_csv(HISTORY_FILE)
            history = pd.concat([old, attempt], ignore_index=True)
        except Exception:
            history = attempt
    else:
        history = attempt
    history.to_csv(HISTORY_FILE, index=False)


def build_subject_results(questions, answer_records):
    rows = []
    for subject in SUBJECTS:
        subject_questions = questions[questions["Subject"] == subject]
        subject_ids = set(subject_questions.index.tolist())
        records = [
            record for record in answer_records
            if record["question_index"] in subject_ids
        ]
        answered = len(records)
        correct = sum(1 for record in records if record["is_correct"])
        accuracy = (correct / answered * 100) if answered else 0.0
        rows.append({
            "Subject": subject,
            "Questions": len(subject_questions),
            "Answered": answered,
            "Correct": correct,
            "Accuracy (%)": round(accuracy, 1)
        })
    return pd.DataFrame(rows)


def get_gamification_stats():
    """Load saved XP and completed quiz attempts."""
    if not GAMIFICATION_FILE.exists():
        return pd.DataFrame(columns=[
            "Timestamp", "Quiz_Mode", "Score", "Total_Questions",
            "Accuracy_Percent", "XP_Earned"
        ])
    try:
        history = pd.read_csv(GAMIFICATION_FILE)
        required = [
            "Timestamp", "Quiz_Mode", "Score", "Total_Questions",
            "Accuracy_Percent", "XP_Earned"
        ]
        if not all(column in history.columns for column in required):
            return pd.DataFrame(columns=required)
        return history
    except Exception:
        return pd.DataFrame(columns=[
            "Timestamp", "Quiz_Mode", "Score", "Total_Questions",
            "Accuracy_Percent", "XP_Earned"
        ])


def save_gamification_attempt(score, total, percentage, mode):
    """Save one completed attempt; the caller guards against duplicate saves."""
    GAMIFICATION_FILE.parent.mkdir(parents=True, exist_ok=True)
    xp_earned = max(0, int(score)) * 10
    if mode == "Full Quiz":
        xp_earned += 20  # Completion bonus for a full quiz.

    attempt = pd.DataFrame([{
        "Timestamp": datetime.now().isoformat(timespec="seconds"),
        "Quiz_Mode": mode,
        "Score": int(score),
        "Total_Questions": int(total),
        "Accuracy_Percent": round(float(percentage), 2),
        "XP_Earned": xp_earned
    }])

    old = get_gamification_stats()
    history = pd.concat([old, attempt], ignore_index=True)
    history.to_csv(GAMIFICATION_FILE, index=False)
    return xp_earned


def get_level_from_xp(total_xp):
    """Every 100 XP advances the learner by one level."""
    return max(1, int(total_xp) // 100 + 1)


def get_badges(score, total, percentage, attempt_count, mode):
    badges = []
    if total > 0 and score == total:
        badges.append(("🏆", "Perfect Score", "You answered every question correctly."))
    if percentage >= 80:
        badges.append(("🌟", "High Achiever", "You reached at least 80% accuracy."))
    if mode == "Full Quiz":
        badges.append(("🎯", "Quiz Completer", "You completed a Full Quiz."))
    if attempt_count >= 5:
        badges.append(("🔥", "Dedicated Learner", "You have completed at least five quiz attempts."))
    return badges


def save_subject_performance_history(subject_results):
    """Save subject-wise results for Full Quiz attempts only."""
    SUBJECT_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    attempt_id = datetime.now().isoformat(timespec="microseconds")
    rows = subject_results.copy()
    rows["Timestamp"] = attempt_id
    rows["Quiz_Mode"] = "Full Quiz"
    rows = rows[["Timestamp", "Quiz_Mode", "Subject", "Questions", "Answered", "Correct", "Accuracy (%)"]]

    if SUBJECT_HISTORY_FILE.exists():
        try:
            old = pd.read_csv(SUBJECT_HISTORY_FILE)
            history = pd.concat([old, rows], ignore_index=True)
        except Exception:
            history = rows
    else:
        history = rows
    history.to_csv(SUBJECT_HISTORY_FILE, index=False)


def get_improvement_comparison():
    """Return the two most recent distinct Full Quiz attempts for comparison."""
    if not SUBJECT_HISTORY_FILE.exists():
        return None, None

    try:
        history = pd.read_csv(SUBJECT_HISTORY_FILE)
        required = {"Timestamp", "Quiz_Mode", "Subject", "Accuracy (%)"}
        if not required.issubset(history.columns):
            return None, None

        history = history[history["Quiz_Mode"].astype(str) == "Full Quiz"].copy()
        if history.empty:
            return None, None

        history["Accuracy (%)"] = pd.to_numeric(history["Accuracy (%)"], errors="coerce")
        timestamps = history["Timestamp"].dropna().astype(str).drop_duplicates().tolist()
        if len(timestamps) < 2:
            return None, None

        # Keep chronological order as stored in the CSV.
        previous_timestamp, latest_timestamp = timestamps[-2], timestamps[-1]
        previous = history[history["Timestamp"].astype(str) == previous_timestamp].copy()
        latest = history[history["Timestamp"].astype(str) == latest_timestamp].copy()
        previous = previous.set_index("Subject")
        latest = latest.set_index("Subject")

        comparison = pd.DataFrame(index=SUBJECTS)
        comparison.index.name = "Subject"
        comparison["Previous Accuracy (%)"] = previous["Accuracy (%)"].reindex(SUBJECTS)
        comparison["Latest Accuracy (%)"] = latest["Accuracy (%)"].reindex(SUBJECTS)
        comparison["Change (percentage points)"] = (
            comparison["Latest Accuracy (%)"] - comparison["Previous Accuracy (%)"]
        ).round(1)
        comparison = comparison.reset_index()
        return comparison, (previous_timestamp, latest_timestamp)
    except Exception:
        return None, None


def make_excel_report(subject_results):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        subject_results.to_excel(
            writer, index=False, sheet_name="Subject Performance"
        )
    return buffer.getvalue()


def build_personalized_study_plan(subject_results):
    """Create a study plan from the subject accuracy in the current Full Quiz."""
    topic_tips = {
        "Python": "Revise variables, data types, conditionals, loops, functions, and common Python libraries.",
        "AI": "Revise AI fundamentals, real-world applications, natural language processing, and computer vision.",
        "Machine Learning": "Revise supervised and unsupervised learning, training/testing data, classification, and model evaluation."
    }

    practice_tasks = {
        "Python": "Solve 5–10 Python MCQs and write a small example using loops or functions.",
        "AI": "Review key AI concepts, then answer 5–10 AI MCQs and explain each correct option.",
        "Machine Learning": "Practise identifying ML types and solve questions about training, testing, and accuracy."
    }

    plan_rows = []
    for _, row in subject_results.iterrows():
        subject = str(row["Subject"])
        answered = int(row["Answered"])
        accuracy = float(row["Accuracy (%)"])

        if answered == 0:
            priority = "Not assessed"
            action = "Attempt this subject's questions in your next Full Quiz."
            task = "Complete a short diagnostic practice session before setting a revision target."
        elif accuracy < 50:
            priority = "High"
            action = "Study this subject first; review the basics before more MCQs."
            task = practice_tasks.get(subject, "Review the basics and practise 5–10 questions.")
        elif accuracy < 70:
            priority = "Medium"
            action = "Revise the topics you missed, then practise more questions."
            task = practice_tasks.get(subject, "Review missed concepts and practise 5–10 questions.")
        else:
            priority = "Maintain"
            action = "Maintain your progress with a short review and mixed practice."
            task = "Review notes briefly and solve 3–5 mixed questions."

        plan_rows.append({
            "Subject": subject,
            "Accuracy (%)": accuracy,
            "Priority": priority,
            "Recommended Action": action,
            "Suggested Practice": task
        })

    plan_df = pd.DataFrame(plan_rows)

    assessed = plan_df[plan_df["Priority"] != "Not assessed"]
    priority_order = {"High": 0, "Medium": 1, "Maintain": 2}
    if not assessed.empty:
        assessed = assessed.assign(
            _priority=assessed["Priority"].map(priority_order),
            _accuracy=pd.to_numeric(assessed["Accuracy (%)"], errors="coerce")
        ).sort_values(["_priority", "_accuracy"], ascending=[True, True])

    lines = [
        "AI SMART QUIZ GAME - PERSONALIZED STUDY PLAN",
        "",
        "This plan is based on your latest Full Quiz subject-wise accuracy.",
        "Suggested routine: study for 25 minutes, take a 5-minute break, then practise questions.",
        ""
    ]

    if assessed.empty:
        lines.append("No subject was assessed in this attempt. Complete a Full Quiz to generate a personalized plan.")
    else:
        day = 1
        for _, row in assessed.iterrows():
            subject = row["Subject"]
            accuracy = float(row["Accuracy (%)"])
            lines.append(f"Priority {day}: {subject} - {accuracy:.1f}% accuracy ({row['Priority']} priority)")
            lines.append(f"Action: {row['Recommended Action']}")
            lines.append(f"Practice: {row['Suggested Practice']}")
            lines.append(f"Topics: {topic_tips.get(subject, 'Review missed concepts and practise questions.')}")
            lines.append("")
            day += 1

        lines.extend([
            "Suggested 7-day routine:",
            "Day 1: Focus on the highest-priority subject.",
            "Day 2: Practise questions for the highest-priority subject and review mistakes.",
            "Day 3: Study the next-priority subject.",
            "Day 4: Practise mixed questions from the two priority subjects.",
            "Day 5: Review the remaining subject and its missed concepts.",
            "Day 6: Take a Full Quiz and compare subject-wise accuracy.",
            "Day 7: Revisit any subject still below 70% accuracy."
        ])

    return plan_df, "\n".join(lines)


def get_daily_streak_stats():
    """Return current streak, longest streak, and saved completion dates."""
    if not DAILY_STREAK_FILE.exists():
        return 0, 0, []

    try:
        history = pd.read_csv(DAILY_STREAK_FILE)
        if "Date" not in history.columns:
            return 0, 0, []
        dates = sorted({
            pd.to_datetime(value, errors="coerce").date()
            for value in history["Date"].dropna().astype(str)
            if pd.notna(pd.to_datetime(value, errors="coerce"))
        })
    except Exception:
        return 0, 0, []

    if not dates:
        return 0, 0, []

    longest = 1
    run = 1
    for previous, current in zip(dates, dates[1:]):
        if (current - previous).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    today = datetime.now().date()
    latest = dates[-1]
    if (today - latest).days > 1:
        current_streak = 0
    else:
        current_streak = 1
        cursor = latest
        for previous in reversed(dates[:-1]):
            if (cursor - previous).days == 1:
                current_streak += 1
                cursor = previous
            else:
                break

    return current_streak, longest, [day.isoformat() for day in dates]


def save_today_streak_activity():
    """Save at most one learning activity per calendar day."""
    DAILY_STREAK_FILE.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now().date().isoformat()
    _, _, saved_dates = get_daily_streak_stats()
    if today not in saved_dates:
        updated = pd.DataFrame({"Date": saved_dates + [today]})
        updated.to_csv(DAILY_STREAK_FILE, index=False)


# -------------------- App heading --------------------
st.title("🧠 AI Smart Quiz Game")
st.write(
    "Test your Python, Artificial Intelligence, and Machine Learning knowledge."
)

try:
    questions = load_questions()
except Exception as error:
    st.error(f"Could not load the question bank: {error}")
    st.stop()

st.success(f"Question bank loaded: {len(questions)} questions")

if len(questions) != 30:
    st.warning(
        f"Your question bank currently contains {len(questions)} questions. "
        "The expected question bank has 30."
    )

# -------------------- Daily Learning Streak --------------------
current_streak, longest_streak, _ = get_daily_streak_stats()
st.subheader("🔥 Daily Learning Streak")
streak_col1, streak_col2 = st.columns(2)
streak_col1.metric("Current Streak", f"{current_streak} day(s)")
streak_col2.metric("Longest Streak", f"{longest_streak} day(s)")
st.caption("Complete at least one quiz per day to keep your streak going.")

# -------------------- Session state --------------------
defaults = {
    "quiz_order": [],
    "question_index": 0,
    "score": 0,
    "answered": False,
    "last_result": None,
    "selected_answer": None,
    "quiz_finished": False,
    "history_saved": False,
    "subject_history_saved": False,
    "gamification_saved": False,
    "streak_saved": False,
    "xp_earned_this_attempt": 0,
    "question_start_times": {},
    "response_times": {},
    "answer_records": [],
    "quiz_mode": "Full Quiz",
    "last_wrong_indices": [],
    "last_full_quiz_records": [],
    "quiz_started": False,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def start_quiz(mode, selected_indices=None):
    if selected_indices is None:
        selected_indices = questions.index.tolist()

    initial_level = get_latest_recommended_difficulty()
    if mode == "Smart Revision":
        # Revision mode must include every previously incorrect question.
        st.session_state.quiz_order = list(selected_indices)
    else:
        first_index = choose_question_index(
            questions, list(selected_indices), initial_level
        )
        st.session_state.quiz_order = [first_index] if first_index is not None else []
    st.session_state.question_index = 0
    st.session_state.score = 0
    st.session_state.answered = False
    st.session_state.last_result = None
    st.session_state.selected_answer = None
    st.session_state.quiz_finished = False
    st.session_state.history_saved = False
    st.session_state.subject_history_saved = False
    st.session_state.gamification_saved = False
    st.session_state.streak_saved = False
    st.session_state.xp_earned_this_attempt = 0
    st.session_state.question_start_times = {}
    st.session_state.response_times = {}
    st.session_state.answer_records = []
    st.session_state.quiz_mode = mode
    st.session_state.quiz_started = True


# -------------------- Start / restart controls --------------------
if not st.session_state.quiz_started:
    st.subheader("Choose your quiz")
    st.write("Full Quiz tests all questions. Smart Revision retries questions you answered incorrectly in your most recent quiz.")
    if st.button("▶️ Start Full Quiz", type="primary"):
        start_quiz("Full Quiz")
        st.rerun()
    if st.session_state.last_wrong_indices:
        st.caption(
            f"You have {len(st.session_state.last_wrong_indices)} incorrect "
            "question(s) available for Smart Revision."
        )
        if st.button("🔁 Start Smart Revision"):
            start_quiz(
                "Smart Revision",
                st.session_state.last_wrong_indices
            )
            st.rerun()
    elif st.session_state.last_full_quiz_records:
        st.info(
            "No incorrect questions from the most recent quiz. "
            "Complete a quiz with mistakes to use Smart Revision."
        )
    st.stop()

if st.button("↩️ Restart Current Quiz"):
    mode = st.session_state.quiz_mode
    if mode == "Smart Revision":
        selected = st.session_state.last_wrong_indices[:]
    else:
        selected = questions.index.tolist()
    start_quiz(mode, selected)
    st.rerun()

# -------------------- Quiz questions --------------------
if not st.session_state.quiz_finished:
    index = st.session_state.question_index

    if index >= len(st.session_state.quiz_order):
        st.session_state.quiz_finished = True
        st.rerun()

    question_row_index = st.session_state.quiz_order[index]
    question = questions.loc[question_row_index]
    current_difficulty = int(question["Difficulty"])
    subject = str(question["Subject"])

    if index not in st.session_state.question_start_times:
        st.session_state.question_start_times[index] = datetime.now().timestamp()

    total_current = len(st.session_state.quiz_order)
    st.progress((index + 1) / total_current)
    st.caption(
        f"{st.session_state.quiz_mode} | Question {index + 1} of {total_current} "
        f"| Subject: {subject} | Difficulty: {LEVEL_NAMES[current_difficulty]}"
    )
    st.subheader(str(question["Question_Text"]))

    options = {
        "A": str(question["Option_A"]),
        "B": str(question["Option_B"]),
        "C": str(question["Option_C"]),
        "D": str(question["Option_D"]),
    }

    # Hint is available before answering.
    hint = question["Hint"]
    if pd.notna(hint) and str(hint).strip():
        with st.expander("💡 Show Hint"):
            st.write(hint)

    with st.form(key=f"question_form_{st.session_state.quiz_mode}_{index}"):
        answer = st.radio(
            "Choose your answer:",
            options=list(options.keys()),
            format_func=lambda key: f"{key}. {options[key]}",
            index=None
        )
        submitted = st.form_submit_button(
            "Submit Answer", disabled=st.session_state.answered
        )

    if submitted and not st.session_state.answered:
        if answer is None:
            st.warning("Please select an answer.")
        else:
            correct_option = str(question["Correct_Option"])
            is_correct = answer == correct_option
            st.session_state.selected_answer = answer
            st.session_state.last_result = is_correct
            st.session_state.answered = True

            started_at = st.session_state.question_start_times.get(
                index, datetime.now().timestamp()
            )
            elapsed = max(0.0, datetime.now().timestamp() - started_at)
            st.session_state.response_times[index] = round(elapsed, 2)

            if is_correct:
                st.session_state.score += 1

            st.session_state.answer_records.append({
                "question_index": int(question_row_index),
                "question_id": question["Question_ID"],
                "subject": subject,
                "chosen_answer": answer,
                "correct_answer": correct_option,
                "is_correct": is_correct,
                "difficulty": current_difficulty,
            })
            st.rerun()

    if st.session_state.answered:
        if st.session_state.last_result:
            st.success("Correct answer!")
        else:
            correct_option = str(question["Correct_Option"])
            st.error(
                f"Incorrect. Correct answer: {correct_option}. "
                f"{options[correct_option]}"
            )

        # Explain My Mistake: show a question-specific explanation when the
        # optional Explanation column exists in questions.csv.
        if not st.session_state.last_result:
            with st.expander("🧠 Explain My Mistake"):
                explanation = question.get("Explanation", "")
                if pd.notna(explanation) and str(explanation).strip():
                    st.write(str(explanation))
                else:
                    st.write(
                        f"The correct answer is **{correct_option}. "
                        f"{options[correct_option]}**."
                    )
                    if pd.notna(hint) and str(hint).strip():
                        st.write("Use this hint to understand the concept:")
                        st.info(str(hint))
                    st.caption(
                        "For a detailed explanation for each question, you can "
                        "add an optional 'Explanation' column to questions.csv. "
                        "Until then, this panel shows the correct answer and hint."
                    )

        if st.button("Next Question", key=f"next_{st.session_state.quiz_mode}_{index}"):
            # Preserve wrong questions from the full quiz for later revision.
            if st.session_state.quiz_mode == "Full Quiz":
                if len(st.session_state.answer_records) >= len(questions):
                    st.session_state.last_full_quiz_records = (
                        st.session_state.answer_records.copy()
                    )
                    st.session_state.last_wrong_indices = [
                        int(record["question_index"])
                        for record in st.session_state.answer_records
                        if not record["is_correct"]
                    ]
                    st.session_state.quiz_finished = True
                else:
                    answered_count = len(st.session_state.answer_records)
                    accuracy_so_far = (
                        st.session_state.score / answered_count * 100
                    ) if answered_count else 0.0
                    times = list(st.session_state.response_times.values())
                    avg_time = sum(times) / len(times) if times else 10.0
                    recommended = recommend_difficulty(
                        accuracy_so_far, current_difficulty, avg_time
                    )
                    remaining = [
                        int(row_index) for row_index in questions.index.tolist()
                        if row_index not in st.session_state.quiz_order
                    ]
                    next_index = choose_question_index(
                        questions, remaining, recommended
                    )
                    if next_index is not None:
                        st.session_state.quiz_order.append(next_index)
                    st.session_state.question_index += 1
            else:
                if st.session_state.question_index + 1 >= len(st.session_state.quiz_order):
                    st.session_state.quiz_finished = True
                else:
                    st.session_state.question_index += 1

            st.session_state.answered = False
            st.session_state.last_result = None
            st.session_state.selected_answer = None
            st.rerun()

# -------------------- Results --------------------
else:
    # Record one learning activity for today when a quiz has been completed.
    if not st.session_state.streak_saved:
        try:
            save_today_streak_activity()
            st.session_state.streak_saved = True
        except Exception as error:
            st.warning(f"Could not save daily streak: {error}")

    total = len(st.session_state.quiz_order)
    score = st.session_state.score
    percentage = score / total * 100 if total else 0.0
    times = list(st.session_state.response_times.values())
    average_response_time = sum(times) / len(times) if times else 0.0

    if st.session_state.quiz_order:
        last_row = questions.loc[st.session_state.quiz_order[-1]]
        current_difficulty = int(last_row["Difficulty"])
    else:
        current_difficulty = 1

    recommended_level = recommend_difficulty(
        percentage, current_difficulty, average_response_time
    )
    recommended_name = get_difficulty_name(recommended_level)

    st.header("🎉 Quiz Completed!")
    st.caption(f"Mode: {st.session_state.quiz_mode}")
    current_streak, longest_streak, _ = get_daily_streak_stats()
    st.success(
        f"🔥 Daily Streak: {current_streak} day(s) | "
        f"🏆 Longest Streak: {longest_streak} day(s)"
    )
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Final Score", f"{score} / {total}")
        st.metric("Average Response Time", f"{average_response_time:.1f} sec")
    with col2:
        st.metric("Accuracy", f"{percentage:.1f}%")
        st.metric("Next Recommended Difficulty", recommended_name)

    # -------------------- Gamification: XP, Levels and Badges --------------------
    st.divider()
    st.subheader("🎮 Your Learning Rewards")
    gamification_history = get_gamification_stats()
    total_xp = int(pd.to_numeric(
        gamification_history.get("XP_Earned", pd.Series(dtype=float)),
        errors="coerce"
    ).fillna(0).sum())
    attempt_count = len(gamification_history)
    current_level = get_level_from_xp(total_xp)
    xp_into_level = total_xp % 100
    xp_to_next_level = 100 - xp_into_level

    reward_col1, reward_col2, reward_col3 = st.columns(3)
    reward_col1.metric("XP Earned This Quiz", int(st.session_state.xp_earned_this_attempt))
    reward_col2.metric("Total XP", total_xp)
    reward_col3.metric("Learner Level", f"Level {current_level}")
    st.progress(xp_into_level / 100)
    st.caption(
        f"{xp_into_level}/100 XP toward the next level "
        f"({xp_to_next_level} XP remaining)."
    )

    badges = get_badges(
        score, total, percentage, attempt_count, st.session_state.quiz_mode
    )
    st.markdown("**Achievements for this attempt**")
    if badges:
        for badge_icon, badge_name, badge_description in badges:
            st.write(f"{badge_icon} **{badge_name}** — {badge_description}")
    else:
        st.info(
            "Keep practising to unlock badges: aim for 80% accuracy, "
            "a perfect score, or five completed quiz attempts."
        )

    st.write(
        f"Based on this attempt, the recommended difficulty for your next quiz "
        f"is **{recommended_name}**."
    )

    if not st.session_state.history_saved:
        try:
            save_quiz_history(
                total, score, percentage, average_response_time,
                recommended_level, st.session_state.quiz_mode
            )
            st.session_state.history_saved = True
        except Exception as error:
            st.error(f"Could not save quiz history: {error}")

    if not st.session_state.gamification_saved:
        try:
            st.session_state.xp_earned_this_attempt = save_gamification_attempt(
                score, total, percentage, st.session_state.quiz_mode
            )
            st.session_state.gamification_saved = True
        except Exception as error:
            st.warning(f"Could not save gamification progress: {error}")

    # Subject performance for questions answered in this attempt.
    subject_results = build_subject_results(
        questions, st.session_state.answer_records
    )

    # Store only Full Quiz subject results; Smart Revision scores are not a
    # fair comparison because they contain only previously incorrect questions.
    if (
        st.session_state.quiz_mode == "Full Quiz"
        and not st.session_state.subject_history_saved
    ):
        try:
            save_subject_performance_history(subject_results)
            st.session_state.subject_history_saved = True
        except Exception as error:
            st.warning(f"Could not save subject-wise comparison history: {error}")

    st.subheader("📊 Subject-wise Performance")
    st.dataframe(subject_results, use_container_width=True, hide_index=True)

    try:
        excel_bytes = make_excel_report(subject_results)
        st.download_button(
            label="📥 Download Excel Performance Report",
            data=excel_bytes,
            file_name="subject_performance_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except ImportError:
        st.warning("Excel export needs openpyxl. Run: pip install openpyxl")

    st.subheader("📊 Accuracy by Subject")

    chart_data = subject_results.copy()

    chart_data["Accuracy (%)"] = pd.to_numeric(
        chart_data["Accuracy (%)"],
        errors="coerce"
    ).fillna(0)

    chart_data = chart_data.set_index("Subject")[["Accuracy (%)"]]

    # Streamlit's st.bar_chart does not support y_min/y_max arguments.
    # Passing the indexed dataframe directly renders the subject accuracy chart.
    st.bar_chart(chart_data)
    # -------------------- Before-and-After Improvement Analysis --------------------
    st.divider()
    st.subheader("📈 Before-and-After Improvement Analysis")
    st.write(
        "This compares your two most recent Full Quiz attempts. Smart Revision "
        "attempts are excluded because they contain only previously incorrect questions."
    )

    comparison_df, comparison_attempts = get_improvement_comparison()
    if comparison_df is None:
        st.info(
            "Complete one more Full Quiz to unlock this analysis. "
            "Your first Full Quiz becomes the baseline; the next Full Quiz shows the change."
        )
    else:
        previous_timestamp, latest_timestamp = comparison_attempts
        previous_date = pd.to_datetime(previous_timestamp, errors="coerce")
        latest_date = pd.to_datetime(latest_timestamp, errors="coerce")
        if pd.notna(previous_date) and pd.notna(latest_date):
            st.caption(
                f"Comparing {previous_date.strftime('%d %b %Y, %I:%M %p')} "
                f"with {latest_date.strftime('%d %b %Y, %I:%M %p')}."
            )

        valid_changes = comparison_df["Change (percentage points)"].dropna()
        if not valid_changes.empty:
            average_change = valid_changes.mean()
            best_change = valid_changes.max()
            col1, col2 = st.columns(2)
            with col1:
                st.metric(
                    "Average Subject Change",
                    f"{average_change:+.1f} percentage points"
                )
            with col2:
                st.metric(
                    "Best Subject Improvement",
                    f"{best_change:+.1f} percentage points"
                )

        def describe_change(value):
            if pd.isna(value):
                return "No comparison data"
            if value > 0:
                return "Improved"
            if value < 0:
                return "Needs more practice"
            return "No change"

        display_comparison = comparison_df.copy()
        display_comparison["Result"] = display_comparison[
            "Change (percentage points)"
        ].apply(describe_change)
        st.dataframe(display_comparison, use_container_width=True, hide_index=True)

        chart_comparison = comparison_df.dropna(
            subset=["Previous Accuracy (%)", "Latest Accuracy (%)"]
        ).set_index("Subject")[["Previous Accuracy (%)", "Latest Accuracy (%)"]]
        if not chart_comparison.empty:
            st.markdown("**Previous vs latest Full Quiz accuracy**")
            st.bar_chart(chart_comparison)

        improved_subjects = comparison_df[
            comparison_df["Change (percentage points)"] > 0
        ]["Subject"].tolist()
        declined_subjects = comparison_df[
            comparison_df["Change (percentage points)"] < 0
        ]["Subject"].tolist()
        if improved_subjects:
            st.success("Improvement seen in: " + ", ".join(improved_subjects) + ".")
        if declined_subjects:
            st.warning(
                "Consider extra practice in: " + ", ".join(declined_subjects) + "."
            )
        if not improved_subjects and not declined_subjects:
            st.info("Your subject-wise accuracy stayed the same between these attempts.")

    attempted = subject_results[subject_results["Answered"] > 0]
    if not attempted.empty:
        lowest = attempted["Accuracy (%)"].min()
        weakest = attempted[attempted["Accuracy (%)"] == lowest]["Subject"].tolist()
        if lowest < 70:
            if len(weakest) == 1:
                weak = weakest[0]
                st.warning(f"Needs Improvement: **{weak}** ({lowest:.1f}% accuracy).")
                tips = {
                    "Python": "Practise Python basics, data types, functions, loops, and libraries.",
                    "AI": "Revise AI concepts, applications, natural language processing, and computer vision.",
                    "Machine Learning": "Practise training/testing data, supervised learning, classification, and model accuracy."
                }
                st.info(f"Personalized practice suggestion: {tips[weak]}")
            else:
                st.warning(
                    f"Needs Improvement: **{', '.join(weakest)}** "
                    f"(each has {lowest:.1f}% accuracy)."
                )
        else:
            st.success("Great job! Every attempted subject is at or above 70% accuracy.")


    # -------------------- Personalized Study Plan --------------------
    # Generate the plan from a Full Quiz, so Smart Revision scores do not
    # accidentally replace the student's broader subject assessment.
    if st.session_state.quiz_mode == "Full Quiz":
        st.divider()
        st.subheader("🗺️ Personalized Study Plan")
        st.write(
            "This plan uses your subject-wise accuracy to help you decide what to "
            "revise first. Lower accuracy means higher revision priority."
        )

        study_plan_df, study_plan_text = build_personalized_study_plan(subject_results)
        st.dataframe(study_plan_df, use_container_width=True, hide_index=True)

        st.markdown("**Your recommended 7-day study routine**")
        st.markdown(
            "- **Day 1:** Focus on your highest-priority subject. Review the basics.\n"
            "- **Day 2:** Practise questions from that subject and review mistakes.\n"
            "- **Day 3:** Work on the next-priority subject.\n"
            "- **Day 4:** Practise mixed questions from your priority subjects.\n"
            "- **Day 5:** Review the remaining subject and its missed concepts.\n"
            "- **Day 6:** Take the Full Quiz again and compare your accuracy.\n"
            "- **Day 7:** Revisit any subject that is still below 70% accuracy."
        )
        st.download_button(
            label="📥 Download Personalized Study Plan",
            data=study_plan_text,
            file_name="personalized_study_plan.txt",
            mime="text/plain",
            key="download_personalized_study_plan"
        )

    # Smart Revision Mode explanation and launch button.
    if st.session_state.quiz_mode == "Full Quiz":
        wrong_count = len(st.session_state.last_wrong_indices)
        st.subheader("🔁 Smart Revision Mode")
        if wrong_count:
            st.write(
                f"You answered **{wrong_count} question(s)** incorrectly. "
                "Smart Revision lets you retry only those questions."
            )
            if st.button("Start Smart Revision", type="primary"):
                start_quiz("Smart Revision", st.session_state.last_wrong_indices)
                st.rerun()
        else:
            st.success("Excellent! You got every question correct, so no revision questions are needed.")
    else:
        st.success("Smart Revision completed. Try the Full Quiz again to check your progress.")
        if st.button("Start Full Quiz Again", type="primary"):
            start_quiz("Full Quiz")
            st.rerun()

    # Attempt history and dashboard.
    if HISTORY_FILE.exists():
        try:
            history = pd.read_csv(HISTORY_FILE)
            st.subheader("📋 Quiz Attempt History")
            history_display = history.copy()
            if "Average_Response_Time_Sec" in history_display.columns:
                display_times = pd.to_numeric(
                    history_display["Average_Response_Time_Sec"],
                    errors="coerce"
                )
                history_display["Average_Response_Time_Sec"] = display_times.map(
                    lambda value: f"{value:.2f} sec" if pd.notna(value) else "Not recorded"
                )
            st.dataframe(history_display, use_container_width=True, hide_index=True)

            st.divider()
            st.header("📈 Performance Dashboard")
            if not history.empty and "Accuracy_Percent" in history.columns:
                history["Accuracy_Percent"] = pd.to_numeric(
                    history["Accuracy_Percent"], errors="coerce"
                )
                valid_accuracy = history["Accuracy_Percent"].dropna()
                if not valid_accuracy.empty:
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Total Attempts", len(history))
                        st.metric("Average Accuracy", f"{valid_accuracy.mean():.1f}%")
                    with col2:
                        st.metric("Best Accuracy", f"{valid_accuracy.max():.1f}%")
                        st.metric("Latest Accuracy", f"{valid_accuracy.iloc[-1]:.1f}%")

                    chart_data = pd.DataFrame({
                        "Attempt": range(1, len(valid_accuracy) + 1),
                        "Accuracy": valid_accuracy.tolist()
                    })
                    st.subheader("📈 Accuracy Progress")
                    st.line_chart(chart_data.set_index("Attempt"))

                    if "Correct_Answers" in history.columns:
                        correct_data = pd.to_numeric(
                            history["Correct_Answers"], errors="coerce"
                        ).dropna().reset_index(drop=True)
                        if not correct_data.empty:
                            correct_data.index = range(1, len(correct_data) + 1)
                            correct_data.index.name = "Attempt"
                            st.subheader("✅ Correct Answers per Attempt")
                            st.bar_chart(correct_data)

                    # -------------------- Learning Trend & Smart Coach --------------------
                    st.divider()
                    st.subheader("🧠 Smart Learning Insights & Study Coach")
                    st.write(
                        "These insights are generated from your saved quiz history. "
                        "Full Quiz attempts are used for trend analysis so short revision "
                        "quizzes do not distort your overall progress."
                    )

                    insight_history = history.copy()
                    if "Quiz_Mode" in insight_history.columns:
                        insight_history = insight_history[
                            insight_history["Quiz_Mode"].astype(str) == "Full Quiz"
                        ].copy()
                    insight_history["Accuracy_Percent"] = pd.to_numeric(
                        insight_history["Accuracy_Percent"], errors="coerce"
                    )
                    insight_history = insight_history.dropna(
                        subset=["Accuracy_Percent"]
                    ).reset_index(drop=True)

                    if insight_history.empty:
                        st.info("Complete a Full Quiz to start receiving learning insights.")
                    else:
                        recent = insight_history.tail(3)
                        recent_average = recent["Accuracy_Percent"].mean()
                        latest_accuracy = float(recent["Accuracy_Percent"].iloc[-1])

                        insight_col1, insight_col2 = st.columns(2)
                        with insight_col1:
                            st.metric("Recent Full Quiz Average", f"{recent_average:.1f}%")
                        with insight_col2:
                            st.metric("Full Quizzes Recorded", len(insight_history))

                        if len(recent) >= 2:
                            first_recent = float(recent["Accuracy_Percent"].iloc[0])
                            change = latest_accuracy - first_recent
                            if change >= 5:
                                st.success(
                                    f"Positive trend: your latest accuracy is {change:.1f} "
                                    "percentage points higher than your earlier recent attempt. "
                                    "Keep practising consistently."
                                )
                            elif change <= -5:
                                st.warning(
                                    f"Your recent accuracy has dropped by {abs(change):.1f} "
                                    "percentage points. Review incorrect answers before the next quiz."
                                )
                            else:
                                st.info(
                                    "Your recent accuracy is relatively stable. Try targeted practice "
                                    "on weaker subjects to move to the next level."
                                )
                        else:
                            st.info(
                                "Complete at least one more Full Quiz to unlock a more reliable "
                                "recent-performance trend."
                            )

                        if latest_accuracy >= 85:
                            st.markdown(
                                "**Smart recommendation:** You are performing strongly. "
                                "Try harder questions and explain the concepts behind each answer."
                            )
                        elif latest_accuracy >= 65:
                            st.markdown(
                                "**Smart recommendation:** Build consistency by reviewing every "
                                "wrong answer, then practise a short mixed quiz."
                            )
                        else:
                            st.markdown(
                                "**Smart recommendation:** Revisit the fundamentals first. "
                                "Study one concept at a time, use hints, and then retry incorrect questions."
                            )

                        if "Average_Response_Time_Sec" in insight_history.columns:
                            recent_times = pd.to_numeric(
                                recent["Average_Response_Time_Sec"], errors="coerce"
                            ).dropna()
                            if not recent_times.empty:
                                avg_recent_time = float(recent_times.mean())
                                st.caption(
                                    f"Average response time across your recent Full Quizzes: "
                                    f"{avg_recent_time:.1f} seconds per question. Focus on accuracy "
                                    "before trying to answer faster."
                                )
        except Exception as error:
            st.error(f"Could not display history/dashboard: {error}")
