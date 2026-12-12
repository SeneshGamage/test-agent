# Test-writing agent

An agent that writes pytest tests, runs them, reads the failures and coverage gaps, and retries.

## Run
    pip install -r requirements.txt
    export GROQ_API_KEY=your-key     # PowerShell: $env:GROQ_API_KEY="your-key"
    python agent.py examples/shop.py

Output: `generated_tests/` (copy next to the module to run) and `report.json`.

## How it works
Generate → check for empty tests → run on a temporary copy → feed back results → repeat
until the target coverage or the round limit.

## Safety and limits
- Generated code gets a temporary folder, a stripped environment and a 60s timeout.
  This is NOT a real sandbox: use Docker for code you don't trust.
- Handles one module, with local imports from the same folder only.
- The empty-test check is basic, and coverage does not prove tests are good. Review them.

## Results
Fill in after running on your own modules: coverage before/after, rounds, tokens, failures seen.
