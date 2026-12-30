"""Test-writing agent: generate tests, run them, feed results back, repeat."""
import argparse, ast, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

from openai import OpenAI

SYSTEM = """You write pytest tests for a Python module.
Reply with ONE complete test file inside a ```python block and nothing else.
Every test must assert real behaviour. Cover edge cases and error paths.
No network or file system access. Never modify the module under test.
If a failure looks like a bug in the module, do not assert the wrong behaviour;
mark that test with @pytest.mark.xfail(strict=True, reason="suspected bug: ...")."""


def extract_code(text):
    match = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
    return match.group(1) if match else None


def weak_tests(code):
    """Return names of tests with no assert and no pytest.raises."""
    weak = []
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            checks = any(
                isinstance(n, ast.Assert)
                or (isinstance(n, ast.Attribute) and n.attr == "raises")
                for n in ast.walk(node)
            )
            if not checks:
                weak.append(node.name)
    return weak


def sandbox(cmd, folder):
    """Wrap a command so it runs in a locked-down Docker container."""
    user = ["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else []
    return ["docker", "run", "--rm", "--network", "none", "--memory", "512m",
            "--cpus", "1", "--pids-limit", "100", "--cap-drop", "ALL", *user,
            "-v", f"{folder}:/work", "-w", "/work", "test-sandbox",
            "timeout", "60", "python", *cmd[1:]]


def run_tests(module, tests, existing=None, docker=False):
    """Run tests on a temporary copy. Returns (passed, coverage, missing, log)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for f in module.parent.glob("*.py"):
            if not f.name.startswith("test_"):
                shutil.copy(f, tmp / f.name)
        if existing:
            shutil.copy(existing, tmp / "test_existing.py")
        if tests:
            (tmp / "test_generated.py").write_text(tests, encoding="utf-8")
        # Keep API keys and other secrets away from generated code.
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        cmd = [sys.executable, "-m", "coverage", "run", "--branch",
               f"--include={module.name},*/{module.name}", "-m", "pytest", "-q"]
        report_cmd = [sys.executable, "-m", "coverage", "json", "-o", "cov.json"]
        if docker:
            cmd, report_cmd = sandbox(cmd, tmp), sandbox(report_cmd, tmp)
            env = None  # Docker does not pass host variables into the container.
        try:
            result = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True,
                                    text=True, timeout=90)
        except subprocess.TimeoutExpired:
            return False, 0.0, [], "Tests timed out."
        subprocess.run(report_cmd, cwd=tmp, env=env, capture_output=True)
        percent, missing = 0.0, []
        if (tmp / "cov.json").exists():
            data = json.loads((tmp / "cov.json").read_text())
            percent = data["totals"]["percent_covered"]
            for info in data["files"].values():
                missing = info["missing_lines"]
                return result.returncode == 0, percent, missing, (result.stdout + result.stderr)[-4000:]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("module", type=Path)
    p.add_argument("--existing", type=Path, help="current test file, for a baseline")
    p.add_argument("--target", type=float, default=90)
    p.add_argument("--max-rounds", type=int, default=4)
    p.add_argument("--model", default="openai/gpt-oss-120b")
    p.add_argument("--docker", action="store_true", help="run tests in a container")
    args = p.parse_args()

    client = OpenAI(api_key=os.environ["GROQ_API_KEY"],
                    base_url="https://api.groq.com/openai/v1", max_retries=5)
    source = args.module.read_text(encoding="utf-8")
    baseline = run_tests(args.module, None, args.existing, args.docker)[1] if args.existing else 0.0
    prompt = f"Module `{args.module.stem}`:\n```python\n{source}\n```"
    if args.existing:
        prompt += f"\nExisting tests (add to these, don't repeat them):\n```python\n{args.existing.read_text()}\n```"

    messages = [{"role": "user", "content": prompt}]
    best, history, tokens_in, tokens_out = None, [], 0, 0

    for round_no in range(1, args.max_rounds + 1):
        reply = client.chat.completions.create(
            model=args.model, max_completion_tokens=3500,
            messages=[{"role": "system", "content": SYSTEM}] + messages)
        tokens_in += reply.usage.prompt_tokens
        tokens_out += reply.usage.completion_tokens
        text = reply.choices[0].message.content or ""
        code = extract_code(text)

        try:
            if code is None:
                raise SyntaxError("no complete python code block in the reply")
            weak = weak_tests(code)
        except SyntaxError as e:
            passed, percent = False, 0.0
            feedback = f"Invalid test file: {e}. Send a shorter, complete file."
        else:
            passed, percent, missing, log = run_tests(args.module, code, args.existing, args.docker)
            feedback = (f"Passed: {passed}. Coverage: {percent:.1f}%.\n"
                        f"Uncovered lines: {missing}\nTests with no checks: {weak}\n{log}")
            if passed and not weak and (best is None or percent > best[0]):
                best = (percent, code)

        history.append({"round": round_no, "passed": passed, "coverage": round(percent, 1)})
        print(history[-1]) 
        if not passed:
            print(feedback[-1500:])
        if best and best[0] >= args.target:
            break
        # Keep only the task and the latest attempt, to fit free-tier token limits.
        messages = [messages[0], {"role": "assistant", "content": text},
                    {"role": "user", "content": feedback + "\nFix it and send the full file."}]

    report = {"baseline": round(baseline, 1), "final": round(best[0], 1) if best else None,
              "rounds": history, "input_tokens": tokens_in, "output_tokens": tokens_out}
    Path("report.json").write_text(json.dumps(report, indent=2))
    if not best:
        sys.exit("No passing test file produced. See report.json.")
    out = Path("generated_tests") / f"test_{args.module.stem}.py"
    out.parent.mkdir(exist_ok=True)
    out.write_text(best[1], encoding="utf-8")
    print(f"Coverage {baseline:.1f}% -> {best[0]:.1f}%. Review {out} before using it.")


if __name__ == "__main__":
    main()
