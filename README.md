# Test-writing agent

An agent that writes pytest tests for a Python module, runs them, reads the failures and coverage gaps, and retries. A human reviews the result before accepting it. Built with AI assistance.

## How it works
1. Sends the module to an LLM (GPT-OSS 120B on Groq).
2. Flags tests that have no `assert` or `pytest.raises`.
3. Runs the tests on a temporary copy of the code.
4. Feeds results and uncovered lines back, until the target (90%) or 4 rounds.
5. Saves the best passing file to `generated_tests/` and a summary to `report.json`.

## Setup (Windows PowerShell)
    pip install -r requirements.txt
    $env:GROQ_API_KEY="your-key"
    docker build -t test-sandbox .
    python agent.py examples/shop.py --docker

On macOS or Linux, use `export GROQ_API_KEY=your-key`.

Options: `--existing FILE` (add to current tests and report a baseline), `--target`, `--max-rounds`, `--model`.

Run the reviewed tests with `python -m pytest examples -v`.

## GitHub Actions
On pull requests from branches in this repository, the workflow runs the agent on added or changed `.py` files and uploads the tests as a `generated-tests` artifact. It never commits them. It needs a `GROQ_API_KEY` repository secret.

## Human review: what I changed
- Removed a test based on a business rule the model invented (free express shipping).
- Corrected misleading comments about rounding.
- Added a zero-quantity case and replaced calculated expected values with plain numbers.

## Safety and limits
- With `--docker`, tests run with no network, limited resources and a time limit. Without it, they run on your machine with a stripped environment, which is not a sandbox.
- Handles one module at a time, with local imports from the same folder only.
- The empty-test check is basic, and coverage does not prove tests are good.

## Results
| Module | Coverage before | Coverage after | Rounds | Notes |
|---|---|---|---|---|
| examples/shop.py | 0% | 100% | 2 | Round 1 had a failing run; fixed on round 2. 1,412 input / 1,719 output tokens. |

## Next steps
- Evaluate on more modules
- Add mutation testing