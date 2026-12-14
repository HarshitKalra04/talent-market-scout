
# Talent Market Scout Agent — Architecture and Design Decisions

## 1. Overview

Talent Market Scout is a human-in-the-loop market research agent built using Python, LangGraph, LangChain, Google Gemini and the Adzuna Jobs API. It accepts a hiring request, retrieves relevant job postings, analyses market signals and generates a structured talent market brief.

The workflow is designed to handle ambiguous requests, improve search coverage and keep the final analysis grounded in retrieved job-posting data.

## 2. LangGraph Architecture

The application uses LangGraph's `StateGraph` with a typed `ScoutState` defined using Python's `TypedDict`.

The graph is divided into the following nodes:

- **Intake:** Reads the requested job role, location and other constraints.
- **Clarification:** Checks whether the request is sufficiently specific.
- **Planning:** Uses Gemini with Pydantic structured output to create relevant job-title search variants.
- **Fetching:** Invokes the Adzuna search tool to retrieve job postings.
- **Broadening:** Expands the search when the number of unique results is below the target, with a maximum of two additional search rounds.
- **Analysis:** Extracts skills and calculates market statistics.
- **Writing:** Produces the final JSON and Markdown reports.

Conditional edges control clarification and determine whether the graph should broaden the search or proceed to analysis.

## 3. Human-in-the-Loop

Human clarification is implemented using LangGraph's `interrupt()` function.

When a request is ambiguous, the clarification node pauses execution and presents targeted questions to the user. The CLI collects the response and resumes the same graph execution using `Command(resume=answers)`.

A `MemorySaver` checkpointer preserves the graph state during the pause and resume cycle.

This prevents the agent from making unsupported assumptions about vague job titles or missing information.

## 4. Job Search Tool and Data Collection

The job search functionality is implemented as a LangChain `@tool` wrapping the Adzuna Jobs API.

The tool is bound to the Gemini model, allowing the model to select job-title search queries based on the generated search plan.

Retrieved postings are normalized into a consistent structure containing fields such as job title, company, location, description, posting date, salary information and source URL.

Duplicate postings are removed using their source IDs, with a title, company and location fallback when an ID is unavailable.

When the result count is below the configured target, the graph conditionally broadens the search. The retry limit prevents uncontrolled repeated API calls.

## 5. Market Analysis and Structured Output

Postings are processed in batches of 20 for skill extraction using Gemini and a Pydantic output schema.

Python is used to calculate quantitative metrics, including:

- Total unique postings.
- Salary disclosure and available salary statistics.
- Frequently requested skills.
- Employer posting frequencies.
- Recent posting counts where timestamps are available.

The final market brief follows a Pydantic `MarketBrief` schema. It includes findings, confidence levels, evidence counts, recommendations and hiring outlook.

The application saves both JSON and Markdown reports for review.

## 6. Failure Modes and Limitations

Adzuna coverage varies by job role and location. API limits, network failures and missing fields can affect the available sample.

Salary values may be missing, predicted or expressed using different pay periods. The current implementation does not reliably normalize all salary periods, so comparisons must be treated cautiously.

LLM-based skill extraction may miss synonyms or classify skills inconsistently. A deterministic keyword-based fallback is included.

The hiring outlook is directional and is not a guaranteed prediction of hiring timelines.

## 7. Future Improvements

Possible improvements include salary currency and pay-period normalization, more robust role and location clarification, a second human approval step for search plans, parallel analysis using LangGraph `Send`, automated evaluation tests, persistent database-backed checkpoints and a client-facing web interface.
