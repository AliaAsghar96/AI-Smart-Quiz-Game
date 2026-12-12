# AI Smart Quiz Game

An interactive quiz application built with Python and Streamlit. The game helps learners practise Python, Artificial Intelligence (AI), and Machine Learning through multiple-choice questions, adaptive difficulty recommendations, performance tracking, and gamified rewards.

## Features

- **30-question quiz bank** covering Python, AI, and Machine Learning (10 questions per subject).
- **Adaptive difficulty recommendation** using a scikit-learn Decision Tree model and quiz performance information.
- **Hints** to help learners work through questions.
- **Subject-wise performance analysis** with accuracy summaries and charts.
- **Performance dashboard** with quiz history and progress metrics.
- **Smart Revision Mode** focused on questions answered incorrectly.
- **Before-and-After Improvement Analysis** comparing recent full-quiz attempts.
- **Daily Learning Streak** to encourage regular practice.
- **Learning Rewards** including XP, learner levels, and achievement badges.
- **Personalized study guidance** and learning insights.
- **Performance report export** for reviewing subject-wise results.

.

## Technologies

- Python
- Streamlit
- Pandas
- scikit-learn
- CSV files for question-bank and quiz-history data

## Project Structure

```text
AI_Smart_Quiz_Game/
├── app.py
├── ai_engine.py
├── data/
│   ├── questions.csv
│   └── user_history.csv
└── README.md
```

Your project may contain additional files. Keep any files already required by your working application.

## Requirements

- Python 3.10 or a compatible Python version
- pip
- A web browser

## Installation and Setup

### 1. Open the project folder

Open the `AI_Smart_Quiz_Game` folder in VS Code.

### 2. Create and activate a virtual environment (recommended)

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can still use the environment's Python executable directly, or use Command Prompt activation:

```bat
.venv\Scripts\activate.bat
```

### 3. Install dependencies

```bash
python -m pip install streamlit pandas scikit-learn
```

## Run the Application

From the project folder, run:

```bash
python -m streamlit run app.py
```

Streamlit will show a local URL in the terminal, usually `http://localhost:8501`. Open that URL in your browser if it does not open automatically.

To stop the application, press `Ctrl + C` in the terminal.

## Data Files

### `data/questions.csv`

The question bank should include the columns expected by the application, such as:

- `Question_ID`
- `Question_Text`
- `Option_A`
- `Option_B`
- `Option_C`
- `Option_D`
- `Correct_Option`
- `Difficulty`
- `Hint`
- `Subject` (if used by your version)

The app may require additional columns depending on your implementation. Keep the existing working CSV structure intact.

### `data/user_history.csv`

This file stores past quiz attempts and is used for historical performance and improvement analysis. The app may create or update it automatically.

**Important:** Back up your `data` folder before editing or replacing CSV files. Do not replace `questions.csv` with an explanations-only CSV.

## How It Works

1. The learner starts a quiz and answers multiple-choice questions.
2. The app records answers and response times.
3. The adaptive-learning component uses performance data to recommend a difficulty level.
4. The results section presents overall and subject-wise performance.
5. Quiz history supports progress tracking and before-and-after comparison.
6. Smart Revision Mode helps learners revisit questions they previously answered incorrectly.
7. XP, levels, badges, and learning streaks encourage continued practice.

## AI Component

The project uses a scikit-learn Decision Tree classifier to recommend quiz difficulty from performance-related features. The recommendation is intended to support a more personalised practice experience. It is a learning aid, not a guarantee of a learner's ability.

## Troubleshooting

- **`ModuleNotFoundError`:** Activate your virtual environment and install the required packages.
- **`IndentationError` or `SyntaxError`:** Check indentation and syntax in `app.py`. Use spaces consistently.
- **Charts or sections do not appear:** Complete a quiz first if the section depends on results, and check the terminal for errors.
- **Question bank fails to load:** Confirm that `data/questions.csv` exists and that its column names match the application code.
- **App is already running:** Stop the existing process with `Ctrl + C`, then run the command again.



## Author

Add your name and course details here before submitting the project.

## License

Add a license if your instructor or institution requires one.
