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
- [x] Week 3: RAG service and LLM evaluation harness
## Day 15: Chunking and embeddings

I split 10 support documents into chunks, turned them into embeddings and stored them in a small vector store (numpy). The chunk counts below come from the chunking step alone, so any embedder gives the same numbers.

| Chunk size (characters) | Overlap | Chunks |
|---|---|---|
| 500 (default) | 100 | 13 |
| 150 | 100 | 66 |
| 150 | 20 | 43 |
| 2000 | 100 | 10 |

**What I noticed:**
- At size 2000, every document fits in one chunk, so chunking does nothing (10 chunks for 10 documents).
- At size 150, a large overlap makes the chunk count balloon (66, against 43 with a small overlap), because each chunk repeats most of the one before it.

**Why both extremes hurt:** Chunks that are too big mix several topics, so one blurry embedding matches many questions weakly and the model gets extra text that isn't relevant. Chunks that are too small cut a rule away from the sentence it belongs to, so the model can see half an answer.

I haven't measured retrieval quality for these settings yet. That comes with the recall@k and MRR evaluation on Day 18.

**Embeddings:** The Gemini index built on the first try (13 chunks from 10 documents). The model that worked was `gemini-embedding-001`, the project default. My key also lists `gemini-embedding-2` and `gemini-embedding-2-preview`.

### Day 16: RAG question-answering API (FastAPI)

The retrieval pipeline is exposed as a small web service.

```bash
python -m uvicorn rag_service.app:get_app --factory --port 8000
# then open http://127.0.0.1:8000/docs
```

| Endpoint | What it does |
|---|---|
| `GET /health` | Returns `{"status": "ok"}` so tools can check the service is alive |
| `POST /ask` | Takes `{"question": "...", "k": 5}` and returns the answer, a `refused` flag and the source chunks with similarity scores |

![API answering a question with sources](docs/day16-api.png)

What I checked:
- **Answerable question** ("How long is the password reset link valid?") returned "30 minutes" with `password-reset` as the top source (score 0.753).
- **Question the documents can't answer** ("Who is the CEO of Canada") returned `refused: true` instead of a made-up answer.
- **Bad input** (too short, too long, blank, `k` out of range or the wrong type) is rejected with **422** before it reaches the model. 13 API tests cover this.
- **Pipeline failures** return a generic **502** to the caller, while the real error goes to the server log. This keeps internal details from leaking.

**Bug I hit:** `/ask` returned 502 because `uvicorn` was running on a different Python than my `.venv`, so `google.genai` was missing. I found it by logging the real exception, and fixed it by starting the server with `python -m uvicorn`.

### Day 17: Golden dataset
`evals/golden.json` is the answer key: 37 questions (3 answerable, 2 not covered by the documents), each with the documents that hold the answer and a reference answer. I checked 3 answers by hand against the source documents and added 5 of my own, including one that needs two documents. The key has its own tests (unique ids, documents exist, unanswerable questions have no documents), because a wrong answer key makes every later score meaningless. 

I tested the key by breaking it on purpose. A misspelled document name is caught by the tests, but pointing a question at a real but wrong document is not. Only checking answers by hand against the source finds that, so the hand check is part of the process.

### Day 18: Retrieval baseline (Gemini embeddings, 37 questions)

| k | recall@k | MRR |
|---|---|---|
| 1 | 0.914 | 0.966 |
| 3 | 1.000 | 0.983 |
| 5 | 1.000 | 0.983 |

- Recall rises with k because questions that need two documents cannot find both with a single slot. By k = 3 every expected document is found.
- MRR is 0.983 from k = 3 on, so the first retrieved chunk is almost always the right one (one question ranked it second).
- No retrieval misses at k = 3 or k = 5. At k = 1 the misses are the multi-document questions.
- For comparison, the offline hash embedder scored recall 0.983 and MRR 0.925 at k = 5. It missed the two-document question that Gemini found.
- Limitation: recall is saturated at 1.0 on this small collection, so these questions can no longer show improvement. Harder paraphrased questions would be the next step.
- At k = 1 the Gemini misses were three two-document questions (q25, q26, q34), which cannot be fully found with one slot, and one real miss: q03 ("How long until my refund shows up?") ranked order-tracking above returns-policy, probably because "shows up" sounds like order status. The answer key was correct. All four are found at k = 3. The offline hash embedder had four single-document misses at k = 1 (q03, q07, q08, q11) because it only matches shared words; Gemini fixed three of them.

### Day 19: LLM-as-judge and faithfulness

`python -m evals.run_eval --limit 8 --no-gate` makes Gemini answer the first 8 golden questions. A second Gemini call then grades each answer from 1 to 5 on two things:

- **Faithfulness:** is every claim in the answer supported by the retrieved documents?
- **Relevance:** does the answer actually answer the question?

**Results (first 8 questions, Gemini embeddings, k = 5):**

| Metric | Value |
|---|---|
| Faithfulness | 5.0 |
| Relevance | 5.0 |
| False refusals | 0 of 8 |
| Judge errors (unreadable judge replies) | 0 |

**I checked the judge by hand.** I read 5 answers against the source documents and scored faithfulness myself, claim by claim (a 5 means every fact in the answer appears in the document):

| id | Question | Judge | My score | Agree? |
|---|---|---|---|---|
| q02 | Who pays return shipping if my jacket arrived torn? | 5 | 5 | yes |
| q03 | How long until my refund shows up? | 5 | 5 | yes |
| q05 | What does standard shipping cost, and is it ever free? | 5 | 5 | yes |
| q06 | How quickly does express shipping arrive? | 5 | 5 | yes |
| q07 | Do you deliver to Germany? | 5 | 5 | yes |

All five answers matched the documents, including the numbers ($4.99, $50, 1 to 2 days, 2 pm Eastern, 7 to 14 days, $19.99, 5 to 7 business days), and the judge agreed with me every time. Its one-line reasons were also accurate.

**What this does and does not show:**
- On clear, single-document questions, the judge is reliable. I found no case where it was too generous or too strict.
- This was 8 easy questions. All of them scored 5 and my five scores matched, so I have **not yet seen the judge on a bad answer**. Faithfulness 5.0 here is a starting point, and it does not prove the assistant never makes things up.
- Next steps: run the full 37 questions with repeats (Day 20) and check the judge on harder cases such as the two-document questions.

**Takeaway:** a judge that nobody has checked is an untested test. I spot-check it against the source documents before trusting its numbers.
- [ ] Week 4: Kubernetes Job, polish
