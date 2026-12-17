# AI Test Automation Platform

![tests](https://github.com/alishanferozali/ai-test-automation-platform/actions/workflows/tests.yml/badge.svg)

A test automation platform built in stages. **Week 1:** Playwright (Python) UI and API suite with Page Object Model, running in parallel across browsers in GitHub Actions and Docker.

## Tech
Python, pytest, Playwright, pytest-xdist, GitHub Actions, Docker

## What is tested
- **UI** (https://www.saucedemo.com): login success and failure, add/remove cart items
- **API** (https://jsonplaceholder.typicode.com): GET, POST, filtering, 404 handling
- **Network mocking:** a UI test that intercepts a request and returns a fake response

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install
pytest                       # run everything
pytest -m smoke              # only smoke tests
pytest --headed              # watch the browser
pytest -n 4                  # run in parallel
```

## With Docker
```bash
docker build -t ai-tests .
docker run --rm -e BROWSER=firefox -v "$(pwd)/reports:/app/reports" ai-tests
```

## Project layout
```text
pages/      Page Object classes (one per web page)
tests/ui/   browser tests
tests/api/  API tests
.github/    CI workflow
```

## Results
_Add a screenshot of the green Actions run and an HTML report here._

## Roadmap
- [x] Week 1: Playwright, CI, Docker
- [ ] Week 2: MCP server and test-generating agent
- [ ] Week 3: RAG service and LLM evaluation harness
- [ ] Week 4: Kubernetes Job, polish
