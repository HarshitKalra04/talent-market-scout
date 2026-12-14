
# Talent Market Scout Agent

A human-in-the-loop talent market research agent built with Python, LangGraph, LangChain, Google Gemini and the Adzuna Jobs API.

## What it does

1. Accepts a hiring request with a job role, location and optional constraints.
2. Detects ambiguous requests and pauses for human clarification using LangGraph `interrupt()`.
3. Resumes the workflow using `Command(resume=...)`.
4. Uses an LLM-bound LangChain tool to retrieve real job postings from Adzuna.
5. Deduplicates postings and broadens searches up to two times when results are insufficient.
6. Extracts skills and calculates salary, employer and posting statistics.
7. Generates a structured, Pydantic-validated JSON report and a Markdown market brief.

## Technology

- Python
- LangGraph
- LangChain
- Google Gemini API
- Adzuna Jobs API
- Pydantic
- Requests

## Setup

Python 3.10 or newer is recommended.

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### macOS/Linux

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### API credentials

Add these variables to your local `.env` file:

- `GEMINI_API_KEY`
- `ADZUNA_APP_ID`
- `ADZUNA_APP_KEY`

Get Gemini credentials from https://aistudio.google.com/ and Adzuna credentials from https://developer.adzuna.com/.

Never upload or commit your `.env` file.

## Run the application

Example:

```bash
python app.py --role "Data Analyst" --location "Bengaluru" --seniority "Entry level"
```

Ambiguous request example:

```bash
python app.py --role "Engineer" --location "Bengaluru"
```

When clarification is required, the application pauses for human input and resumes the same workflow.

## Sample runs

Two completed sample runs are included:

- `outputs/clear/` — Data Analyst, Bengaluru.
- `outputs/ambiguous/` — Data Engineer, Bengaluru, following human clarification.

Each sample contains a JSON report and a Markdown report.

To run the samples again:

```bash
python app.py --sample clear
python app.py --sample ambiguous
```

These commands make fresh API requests.

## Architecture

```text
Intake
  |
  v
Clarification Check
  |
  +---- Ambiguous ----> Human Input / Resume
  |                          |
  +--------------------------+
  |
  v
Search Planning
  |
  v
Job Search Tool
  |
  v
Deduplication
  |
  v
Conditional Search Broadening (maximum 2 retries)
  |
  v
Market Analysis
  |
  v
Structured Report Generation
  |
  v
JSON + Markdown Reports
```

## Project structure

```text
talent-market-scout/
|
|-- app.py
|-- graph.py
|-- state.py
|-- schemas.py
|-- config.py
|-- prompts.py
|-- tools.py
|-- search.py
|-- analysis.py
|-- requirements.txt
|-- .env.example
|-- README.md
|-- writeup.md
|
|-- samples/
|   |-- clear_request/
|   |-- ambiguous_request/
|
|-- outputs/
    |-- clear/
    |-- ambiguous/
```

## Limitations

- Adzuna coverage varies by role and location.
- Salary information may be missing or inconsistent in pay periods.
- Salary figures are not automatically annualized.
- Skill extraction uses LLM analysis with a keyword-based fallback.
- Hiring outlook is directional and should be reviewed by a human.
- Search results represent an API snapshot, not the entire job market.

## Security

Never commit API keys, `.env` files or private credentials. Keep your API credentials local and rotate them if accidentally exposed.
