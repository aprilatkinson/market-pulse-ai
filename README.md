## Market Pulse — AI Signal & Marketing Decision Engine

AI-powered marketing intelligence pipeline that converts real-world news signals into structured marketing insights, risk-aware analysis, and executive-ready recommendations.
This project demonstrates how production AI systems can support marketing and commercial teams by transforming unstructured information into consistent, actionable decision inputs using multi-provider LLM orchestration and schema-validated outputs.

## Overview

Marketing and GTM teams are increasingly impacted by rapid platform changes, AI developments, regulatory updates, and market volatility. Monitoring these signals manually is time-consuming and inconsistent.
Market Pulse automates this process by:
Fetching news articles from external data sources
Extracting objective business signals
Generating structured marketing briefs
Evaluating marketing and platform risks
Producing executive-level recommendations
The system is designed to reflect real-world AI integration patterns used in production environments, including reliability mechanisms, fallback providers, and strict output validation.

## Architecture

The system follows a structured decision pipeline:

News API
   ↓
Deterministic Tagging & Routing
   ↓
Signal Extraction (Objective Layer)
   ↓
Marketing Brief Generation (Structured Interpretation)
   ↓
Executive Recommendation (Decision Layer)
   ↓
Markdown + JSON Output

## Processing Stages
1. Signal Extraction (Objective Layer)
Extracts factual signals from articles without interpretation.
Examples:
-platform changes
-pricing or monetization shifts
regulatory developments
-product launches
-market signals

Output is validated against a strict schema using Pydantic.

2. Marketing Brief Generation
Transforms signals into structured marketing intelligence:

What happened
-Why it matters for marketers
-Audiences impacted
-Channel opportunities
-Actionability score
-Risk score and domains

Recommended actions
This layer converts information into operational marketing context.

3. Executive Recommendation
Produces a concise decision-oriented recommendation designed for:
VP Marketing
GTM leaders
Commercial decision makers
This layer prioritizes clarity and action over explanation.

## Key Features
Multi-Provider LLM Architecture
OpenAI used for structured summarization and briefing
Anthropic used for nuanced analysis
Automatic fallback if a provider fails or is unavailable
This mirrors production reliability patterns used in enterprise AI systems.
Structured Outputs (Production Pattern)
All AI outputs are:
schema-defined
JSON validated
repaired automatically if malformed
This prevents downstream failures and ensures consistent outputs.

Risk-Aware Marketing Intelligence
Each article is evaluated across:
regulatory risk
brand safety risk
platform dependency
market volatility
privacy/security implications

This reflects governance-aware AI usage for marketing decision making.
Cost Tracking
The system tracks:

input/output tokens
estimated cost per request
total run cost
average cost per article
This enables budget-aware AI deployment.
Reliability Features
Provider fallback logic
Retry handling
Rate limiting
JSON repair loop
Deterministic pre-tagging
Caching to avoid re-processing identical articles

## Technology Stack

Python 3.10+
OpenAI API
Anthropic API
NewsAPI (external data source)
Pydantic (schema validation)
pytest (unit testing)
asyncio (optional concurrent processing)
dotenv (environment configuration)

## Project Structure
market-pulse-ai/
│
├── config.py              # Environment and runtime configuration
├── news_api.py            # External API integration
├── llm_providers.py       # Multi-provider LLM orchestration
├── summarizer.py          # Core pipeline logic
├── schemas.py             # Pydantic data models
├── signals.py             # Signal extraction schemas
├── cache.py               # Response caching layer
├── main.py                # Application entry point
├── test_summarizer.py     # Unit tests
│
├── results/               # Generated reports (JSON + Markdown)
├── requirements.txt
├── .env.example
└── README.md

## Setup
1. Install dependencies
pip install -r requirements.txt

2. Configure environment variables
Copy the example file:
cp .env.example .env


Add your API keys:
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key
NEWS_API_KEY=your-key

Running the Application
python main.py
You can choose:
headline mode
search query mode
synchronous or async processing
number of articles to process
Outputs are generated in:

/results


as both:

structured JSON artifacts

executive Markdown briefings

Running Tests
pytest -v


All tests validate:

schema correctness

routing logic

caching behavior

pipeline integrity

Example Output

Generated reports include:

Executive Summary

Objective Signals

Marketing Impact Analysis

Risk Scoring

Executive Recommendation

Cost Summary

This format is intended to resemble internal marketing intelligence briefings used by commercial teams.

Design Considerations

This project intentionally separates:
Facts (signals)
Interpretation (marketing brief)
Decision guidance (executive recommendation)
This separation improves reliability and aligns with emerging AI governance practices where decision layers must remain explainable.
Future Improvements
Potential extensions include:
persistent storage (SQLite/Postgres)
trend clustering across articles
scheduled daily runs
dashboard or API interface
governance rule engine integration
multi-market signal comparison

Author
April Atkinson
AI Marketing & GTM Transformation Consultant
