# 🤖 AI-Based Code Reviewer

> Industrial Oriented Mini Project  
> P.Chaturya | J.Rahul | K.Jayan Sai  
> Under guidance of Dr. T. Prabakaran

---

## Features

- 🔐 User Authentication (Register / Login) backed by SQLite
- 🌐 Multi-language support: Python, JavaScript, Java, C, C++, PHP, Ruby, Go
- 🔍 Rule-based Code Analysis — bugs, security issues, efficiency smells
- 📊 ML-inspired Scoring System (1–10) with per-dimension breakdown
- 💡 Smart Suggestion Engine
- 📈 Score Visualisation Chart (Matplotlib)
- 📄 PDF Report Generation (ReportLab)
- 📜 Review History tracking

---

## Setup & Run

```bash
# 1. Create & activate a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the app
streamlit run app.py
```

The app opens at **http://localhost:8501** in your browser.

---

## Project Structure

```
ai_code_reviewer/
├── app.py           # Main Streamlit application
├── analyzer.py      # Code analysis engine
├── db.py            # SQLite database helpers
├── report.py        # PDF report generation
├── requirements.txt
└── README.md
```

---

## Architecture

```
User Browser
    │
    ▼
Streamlit (Frontend / UI Layer)
    │
    ├──► analyzer.py  ──► Rule-based + scoring engine
    ├──► db.py        ──► SQLite (auth + history)
    └──► report.py    ──► ReportLab PDF generation
```

---

## Scoring Algorithm

| Dimension    | Weight | Basis                              |
|--------------|--------|------------------------------------|
| Cleanliness  | 30%    | Security + bug + efficiency smells |
| Structure    | 25%    | Function & class count             |
| Comments     | 20%    | Comment ratio to total lines       |
| Loops        | 15%    | Control-flow density               |
| Length       | 10%    | Lines of code completeness         |

Final score is clamped to **1–10**.
