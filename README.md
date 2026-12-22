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
## Results
CI runs the suite on Chromium and Firefox and uploads the HTML report and traces as artifacts.

![GitHub Actions run](docs/week1-actions.png)
![HTML test report](docs/week1-report.png)
![Docker run](docs/week1-docker.png)
- [x] Week 2: MCP server and test-generating agent
## Playwright MCP demo(Gemini CLI controlling a browser)
![Gemini CLI driving a browser through the Playwright MCP server](docs/day10-playwright-mcp.png)

### My own MCP server with path restrictions
The server exposes test tools to AI clients, and refuses files outside `tests/` and `pages/`. Tested with the MCP Inspector and Gemini CLI.
![MCP server reading api/test_posts.py file](docs/mcp-server.png)
![Inspector rejecting a path outside the allowed folders](docs/guardrail-inspector.png)
![Gemini CLI hitting the same guardrail](docs/guardrail-gemini-CLI.png)
## Week 2: AI test-writing agent
A function-calling agent (Gemini API, `gemini-3.5-flash-lite`) turns a user story into a Playwright test, runs it and repairs failures. It can only write `test_gen_*.py` files inside `tests/generated/`, and stops after 8 steps. Generated tests were reviewed by hand before being committed.

**Experiment:** story `stories/add_to_cart.md`, same story run 3 times per prompt version. Raw logs are in `docs/runs/`.

| Prompt version | Runs | Passed in the end | Passed first try | Avg steps | Avg tokens in | Avg tokens out | Tests per run |
|---|---|---|---|---|---|---|---|
| v1 (baseline) | 3 | 3/3 | 3/3 | 3.7 | 6,293 | 450 | 1 |
| v2 (slugs, naming rules, happy-path + negative test) | 3 | 3/3 | 3/3 | 3.0 | 5,370 | 425 | 2 |

**Findings**
- Both prompt versions passed on every run, so 3 runs per version cannot show a difference in pass rate.
- v2 produced two tests per run (happy path plus a negative test), where v1 produced one.
- In v1 run 3 the agent rewrote an already passing test, which cost two extra steps and about 4,500 more input tokens. That outlier makes the v1 averages look worse than the other two v1 runs.
- A passing run does not prove the test is good. See the review notes below.

**Limits:** 3 runs per version is a very small sample, one story, one model. These numbers describe this experiment only and are not a general success rate.
- [ ] Week 3: RAG service and LLM evaluation harness
- [ ] Week 4: Kubernetes Job, polish
