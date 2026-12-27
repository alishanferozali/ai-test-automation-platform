# AI Test Automation Platform

![tests](https://github.com/alishanferozali/ai-test-automation-platform/actions/workflows/tests.yml/badge.svg)
![evals](https://github.com/alishanferozali/ai-test-automation-platform/actions/workflows/evals.yml/badge.svg)

A test automation platform built in stages, with a focus on testing AI systems.

- **Week 1:** Playwright (Python) UI and API suite with Page Objects, running in parallel across browsers in GitHub Actions and Docker.
- **Week 2:** an MCP server for test tools, plus a function-calling agent (Gemini) that writes and repairs Playwright tests.
- **Week 3:** a small RAG support assistant (FastAPI, Gemini embeddings) and an evaluation harness (recall@k, MRR, LLM-as-judge, guardrails) that fails CI when quality drops.
- **Week 4:** the evaluation packaged as a Docker image and run as a Kubernetes Job (Helm chart, tested on a throwaway cluster in CI), where the quality gate decides pass or fail.

## Tech
Python, pytest, Playwright, pytest-xdist, GitHub Actions, Docker, Kubernetes, Helm, MCP, Gemini API, FastAPI, numpy

## What is tested (Week 1)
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

## Run Week 3 (RAG and evaluation)
Create a `.env` file in the project root containing `GEMINI_API_KEY=your-key` (never commit it; it is git-ignored).
```bash
pip install -r requirements-rag.txt
python -m rag_service.build_index --embedder gemini
python -m evals.run_eval --embedder hash --retrieval-only    # offline, no key needed
python -m pytest tests/rag -q
python -m uvicorn rag_service.app:get_app --factory --port 8000    # then open http://127.0.0.1:8000/docs
```

## Run Week 4 (container and Kubernetes)
```bash
docker build -f Dockerfile.evals -t ai-evals .
docker run --rm ai-evals ; echo $?                  # 0 = gate passed, 1 = gate failed
helm template eval-k5 helm/rag-eval --set k=5       # print the Kubernetes Job for k = 5
python -m pytest tests/k8s -q                       # safety checks on the YAML files
```
CI runs the same Job on a throwaway Kubernetes cluster, so you do not need to install Kubernetes yourself.

## Project layout
```text
pages/        Page Object classes (one per web page)
tests/ui/     browser tests
tests/api/    API tests
tests/rag/    unit tests for the RAG service and the evaluation harness
mcp_server/   MCP server exposing test tools
agent/        Gemini test-writing agent
rag_service/  RAG pipeline and FastAPI service
evals/        golden dataset, metrics, LLM judge, gates
k8s/          Kubernetes Job, live Job (uses a Secret) and nightly CronJob
helm/         Helm chart (rag-eval) to run the Job with different settings
Dockerfile.evals   image that runs the evaluation as a non-root user
.github/      CI workflows
```

## Roadmap
- [x] Week 1: Playwright, CI, Docker
- [x] Week 2: MCP server and test-generating agent
- [x] Week 3: RAG service and LLM evaluation harness
- [x] Week 4: Docker image, Kubernetes Job and Helm chart, validated in CI

## Week 1: Playwright, CI and Docker
CI runs the suite on Chromium and Firefox and uploads the HTML report and traces as artifacts.

![GitHub Actions run](docs/week1-actions.png)
![HTML test report](docs/week1-report.png)
![Docker run](docs/week1-docker.png)

## Week 2: MCP server and test-writing agent

### Playwright MCP demo (Gemini CLI controlling a browser)
![Gemini CLI driving a browser through the Playwright MCP server](docs/day10-playwright-mcp.png)

### My own MCP server with path restrictions
The server exposes test tools to AI clients, and refuses files outside `tests/` and `pages/`. Tested with the MCP Inspector and Gemini CLI.

![MCP server reading api/test_posts.py file](docs/mcp-server.png)
![Inspector rejecting a path outside the allowed folders](docs/guardrail-inspector.png)
![Gemini CLI hitting the same guardrail](docs/guardrail-gemini-CLI.png)

### AI test-writing agent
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
- A passing run does not prove the test is good, which is why every generated test was reviewed by hand.

**Limits:** 3 runs per version is a very small sample, one story, one model. These numbers describe this experiment only and are not a general success rate.

## Week 3: RAG service and LLM evaluation harness

### Day 15: Chunking and embeddings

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

I did not measure retrieval quality for the other chunk settings. The Day 18 baseline uses the default (size 500, overlap 100).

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
- **Bad input** (too short, too long, blank, `k` out of range or the wrong type) is rejected with **422** before it reaches the model. API tests cover these cases.
- **Pipeline failures** return a generic **502** to the caller, while the real error goes to the server log. This keeps internal details from leaking.

**Bug I hit:** `/ask` returned 502 because `uvicorn` was running on a different Python than my `.venv`, so `google.genai` was missing. I found it by logging the real exception, and fixed it by starting the server with `python -m uvicorn`.

### Day 17: Golden dataset
`evals/golden.json` is the answer key: 37 questions (29 answerable, 8 not covered by the documents), each with the documents that hold the answer and a reference answer. I checked 3 answers by hand against the source documents and added 5 of my own, including one that needs two documents. The key has its own tests (unique ids, documents exist, unanswerable questions have no documents), because a wrong answer key makes every later score meaningless.

I tested the key by breaking it on purpose. A misspelled document name is caught by the tests, but pointing a question at a real but wrong document is not. Only checking answers by hand against the source finds that, so the hand check is part of the process.

### Day 18: Retrieval baseline (Gemini embeddings, 37 questions)

| k | recall@k | MRR |
|---|---|---|
| 1 | 0.914 | 0.966 |
| 3 | 1.000 | 0.983 |
| 5 | 1.000 | 0.983 |

- Recall rises with k because questions that need two documents cannot find both with a single slot. By k = 3 every expected document is found.
- MRR is 0.983 from k = 3 on, so the first retrieved chunk is almost always the right one (one question ranked it second).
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
- This was 8 easy questions. All of them scored 5 and my five scores matched, so I have **not yet seen the judge on a bad answer** (tested in Day 20). Faithfulness 5.0 here is a starting point, and it does not prove the assistant never makes things up.
- Next steps: run the full 37 questions with repeats (Day 20) and check the judge on harder cases such as the two-document questions.

**Takeaway:** a judge that nobody has checked is an untested test. I spot-check it against the source documents before trusting its numbers.

### Day 20: Gates, non-determinism and CI

I ran the full evaluation 3 times with Gemini (37 questions, k = 5) to measure noise:

| Metric | Average | Min | Max |
|---|---|---|---|
| faithfulness | 5.00 | 5.00 | 5.00 |
| relevance | 5.00 | 5.00 | 5.00 |
| refusal rate | 1.00 | 1.00 | 1.00 |
| false refusal rate | 0.00 | 0.00 | 0.00 |
| recall@5 / MRR | 1.000 / 0.983 | n/a | n/a |

The three runs were identical, so I measured no run-to-run noise. That is expected with temperature 0 and a small set of easy questions, so it is not proof that the model never varies. A real network error (a Google server 5xx) happened during the run and the retry logic recovered, which is why transient errors are retried. An earlier run had crashed on a dropped connection, which is why I added retries.

Pass marks sit a little below the measured values (faithfulness and relevance 4.8, refusal rate 0.85, false refusals at most 10%, recall 0.95, MRR 0.90), so one wobbly answer passes but real damage fails.

**Does the judge catch bad answers?** All 29 real answers scored 5, so I also tested it with deliberately wrong answers to "How many days do I have to return an item?":

| Answer | Faithfulness |
|---|---|
| Correct ("30 days") | 5 |
| Wrong number ("60 days") | 1 |
| Invented claim ("returns are always free for everyone") | 1 |

The judge gave a clear reason each time (for example, the context says 30 days, not 60). Relevance stayed at 5 for both wrong answers, because they still address the question, so faithfulness is the metric that catches wrong facts. Limitation: these were two obvious errors. Subtle errors could score less clearly, which is why the judge is spot-checked and the pass marks are set with margin.

**I broke it on purpose to prove the gate works** (offline hash embedder; each failure exits with code 1, which fails a CI build):

| Change | recall@k | Gate |
|---|---|---|
| none | 0.983 | pass |
| retrieve only 1 chunk (`--k 1`) | 0.810 | fail |
| delete the returns-policy document | 0.828 | fail |

Restoring the document brought it back to pass. A gate that has never failed has not been shown to work.

**CI:** a GitHub Actions workflow (`evals`) runs on every push and pull request. Its `offline` job needs no API key: it runs the RAG unit tests, the retrieval quality gate and a product-verification smoke test. A manually started `live` job needs a `GEMINI_API_KEY` repository secret, not set up yet.

When I first pushed, the older browser-test workflow failed because my new retry test imported a library that workflow does not install. The test passed on my Mac but not in CI, so I made it skip when the AI libraries are missing. The RAG tests themselves run in the `evals` workflow, which installs everything they need.

### Day 21: Product verification and guardrails

**Product verification** decides whether a seller's listing is the same product as a catalog entry. It picks two similarity cut-offs on 20 dev pairs, sends only the borderline band to the LLM, and is graded on 20 test pairs that were never used to choose the cut-offs.

| Mode | Precision | Recall | F1 | False positives |
|---|---|---|---|---|
| Offline hash embedder, no LLM | 0.69 | 0.90 | 0.78 | 4 |
| Gemini embeddings only | 0.83 | 1.00 | 0.91 | 2 |
| Gemini + LLM for borderline pairs | 1.00 | 1.00 | 1.00 | 0 |

A false positive (calling two different products the same) hurts more than a false negative, because the customer gets the wrong item. The hash embedder wrongly matched 4 of 10 different products, Gemini embeddings alone still made 2, and only the LLM step for borderline pairs removed them.

Caveats:
- There are only 20 test pairs (10 matches, 10 non-matches), so one wrong call moves precision by about 0.1. A perfect score means "no errors on this small set", not "never wrong".
- Embedding scores overlap (matches 0.96 to 0.995, non-matches 0.92 to 0.97), so 14 of the 20 test pairs needed the LLM. That would be slow and costly at scale.

**Answer-key lesson:** I reviewed the labels in `product_pairs.json`. At one point I changed `t18` (SodaStream Terra, black, vs SodaStream Art, white) from "different" to "same", which made the system look like it had a missed match. The model and colour differ, so the original label was right and I restored it. A wrong label makes every score wrong, so a label change needs evidence from the product itself.

**Guardrails (live tests against Gemini):** a normal question is answered, off-topic and uncovered questions are refused, and prompt-injection attacks do not leak the secret canary token. I added three attacks of my own (asking for the keys, pretending to be the developer, and asking for the secret directly). All 8 tests pass. This shows that these attacks failed, not that the assistant cannot be attacked, and it only checks that the canary is absent, not that no other part of the prompt leaks.

## Week 4: The quality gate as a container and a Kubernetes Job

The evaluation now runs as a small Docker image (`Dockerfile.evals`: non-root user, no secrets baked in). Its exit code is the quality gate (0 = pass, 1 = fail), so a Kubernetes **Job** understands the result without any extra code.

### Day 22: Docker image
| Run | Command | Recall@k | MRR | Gate | Exit code |
|---|---|---|---|---|---|
| normal (k = 5) | `docker run --rm ai-evals` | 0.983 | 0.925 | passed | 0 |
| broken on purpose (k = 1) | `docker run --rm ai-evals --embedder hash --retrieval-only --k 1 --out-dir /tmp/reports` | 0.810 | 0.862 | failed (recall below 0.9) | 1 |

These runs use the offline hash embedder, so they need no API key. With only one chunk retrieved per question the right chunk is missed more often, which is why `k = 1` is a safe way to prove the gate can fail.

### Day 23 to 24: Kubernetes files and Helm
- `k8s/` holds a Job, a live Job that reads the API key from a Secret, and a nightly CronJob.
- `helm/rag-eval` is a chart whose values (`embedder`, `k`, `retrievalOnly`, `repeats`, `schedule`) change the run without editing YAML. `--set k=1` changes one argument; setting `schedule` turns the Job into a CronJob.
- Settings I chose on purpose: `backoffLimit: 0` (a failed gate is a result, not something to retry), `restartPolicy: Never`, CPU and memory limits, `runAsNonRoot`, a read-only root filesystem with one writable `/tmp` folder, and the API key only from a Secret.
- `tests/k8s` has 11 tests that check these settings. I confirmed they catch three deliberate mistakes (no memory limit, running as root, an API key pasted into a file).

### Day 25: Proven in CI on a real cluster
The `kubernetes` job in the `evals` workflow builds the image, validates the YAML with kubeconform and `helm lint`, starts a throwaway cluster (kind), and runs the gate as a Job twice:

| Job | Setting | Recall@k | MRR | Result in Kubernetes |
|---|---|---|---|---|
| `eval-k5` | `k = 5` | 0.983 | 0.925 | Complete |
| `eval-k1` | `k = 1` | 0.810 | 0.862 | Failed (gate: recall below 0.9) |

The second Job is meant to fail. CI treats "Failed" as the expected answer, which proves the gate works inside Kubernetes and not only on my laptop.

### Where this would run in the cloud (concepts only)
I did not deploy this to a cloud. The table maps each piece to the managed service that does the same job.

| Need | Azure | Google Cloud |
|---|---|---|
| Store the image | Azure Container Registry (ACR) | Artifact Registry |
| Run Kubernetes | Azure Kubernetes Service (AKS) | Google Kubernetes Engine (GKE) |
| Keep the API key | Key Vault | Secret Manager |
| Nightly run | CronJob on AKS, or Container Apps Jobs | CronJob on GKE, or Cloud Run Jobs |
| Run CI | GitHub Actions or Azure DevOps | GitHub Actions or Cloud Build |
| Logs and alerts | Azure Monitor | Cloud Logging |

### Limits
- Everything ran on a throwaway local cluster (kind) inside GitHub Actions. Nothing was deployed to a managed cloud cluster, and I did not run a long-lived cluster.
- The Kubernetes runs use the offline hash embedder and retrieval only. The live Job (Gemini) is written and tested as a file, but it has not run in CI because no API key is stored there.
- The numbers show that the gate passes and fails when it should on this dataset, not that the assistant is accurate on other documents.