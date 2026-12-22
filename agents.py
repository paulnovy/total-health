"""Run separate local OpenClaw turns. Model output is a request, never a command."""

import json
import os
import subprocess
import tempfile

MODEL = "qwen3"
CONFIG = {
    "agents": {"defaults": {"skipBootstrap": True}},
    "tools": {"deny": ["*"]},
    "models": {"providers": {"local": {
        "baseUrl": "http://127.0.0.1:18592/v1", "api": "openai-completions",
        "apiKey": "local", "models": [
            {"id": MODEL, "name": MODEL, "contextWindow": 16384, "maxTokens": 128}
        ]
    }}}
}


def request(role, task, data, choices):
    """No mailbox, report, full chat, file path or secret is passed in the prompt."""
    prompt = (f"You are the {role} agent in a synthetic event workflow. {task}\n"
              f"Input: {json.dumps(data)}\n"
              f"Do not call tools. Reply with only one exact action name: {' or '.join(choices)}. /no_think")
    with tempfile.TemporaryDirectory() as work:
        state = os.path.join(work, "state")
        os.mkdir(state, mode=0o700)
        env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "TMPDIR": work}
        result = subprocess.run([
            "openclaw", "agent", "exec", "--isolated", "--code-mode", "direct",
            "--local-model-lean", "--state-dir", state,
            "--cwd", work, "--model", "local/" + MODEL, "--thinking", "off",
            "--json", "--timeout", "120", "--config-override", json.dumps(CONFIG),
            "--message-file", "-",
        ], cwd=work, env=env, input=prompt, text=True, capture_output=True, timeout=145)
    if result.returncode:
        raise RuntimeError(f"OpenClaw {role} failed: {result.stderr[-400:]}")
    turn = json.loads(result.stdout)
    action = turn["final"].strip().upper()
    if action.startswith("[[") and action.endswith("]]"):
        action = action[2:-2].strip()
    if not turn["ok"] or action not in choices:
        raise RuntimeError(f"No valid action from {role}. Review required.")
    print(f"OpenClaw / {role} [{turn['provider']}/{turn['model']}]: {action}", flush=True)
    return action
