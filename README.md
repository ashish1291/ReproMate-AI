# ReproMate AI

**AI-Powered Bug Analysis and Automated Testing Assistant**

ReproMate AI helps developers analyze bugs, generate reproduction steps, create browser test plans, and execute automated tests using Playwright.

## Features

- **AI Bug Analysis:** Analyzes bug descriptions and logs using AI.
- **Structured Bug Reports:** Generates bug titles, summaries, severity, possible causes, and expected vs. actual behavior.
- **Reproduction Steps:** Generates step-by-step instructions to reproduce bugs.
- **Automated Browser Testing:** Executes browser actions using Playwright.
- **Test Results:** Reports PASS or FAIL based on test execution.
- **Evidence Collection:** Captures screenshots and browser execution details.
- **Test History:** Stores previous test reports locally using SQLite.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Data Validation | Pydantic |
| AI Integration | Adaption |
| Browser Automation | Playwright |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |

## Project Structure

```text
ReproMate-AI/
├── Backend/
│   ├── main.py
│   ├── ai_service.py
│   ├── database.py
│   ├── schemas.py
│   ├── test_planner.py
│   └── playwright_runner.py
├── frontend/
│   ├── app.html
│   ├── index.html
│   └── static/
│       └── style.css
├── .gitignore
└── README.md
```

## Setup Instructions

1. Clone this repository.
2. Create and activate a Python virtual environment.
3. Install the required dependencies.
4. Configure your Adaption API credentials through environment variables.
5. Install the Playwright browser dependencies.
6. Start the FastAPI server.

Run the backend:

```bash
python -m uvicorn Backend.main:app --reload
```

Open the application:

```text
http://127.0.0.1:8000/app
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

## Usage

1. Enter the website URL.
2. Describe the bug.
3. Optionally provide logs.
4. Generate an AI-powered bug analysis.
5. Review the reproduction steps.
6. Execute the automated browser test.
7. Review the PASS/FAIL result and generated evidence.

## Team

Built for Rack It Up 2026 – Developer Tools & Infrastructure Hackathon.

## Security

- API credentials must be configured locally and must never be committed to the repository.
- Local database and test evidence are excluded from version control.
