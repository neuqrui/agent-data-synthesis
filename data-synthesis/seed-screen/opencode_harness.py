"""Run the four screening roles in isolated local OpenCode sessions."""

from base64 import b64encode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from agents import NoRedirect, ROLE_PROMPTS, parse_answer


PROVIDER = "local-screen"


class AgentSession:
    def __init__(self, server, session_id):
        self.server, self.id = server, session_id
        self.last_message = None

    def generate(self, messages, metrics):
        started = time.monotonic()
        text = messages[-1]["content"]
        self.server.request(f"/api/session/{self.id}/prompt", {"text": text})
        self.server.request(f"/api/experimental/session/{self.id}/wait", {}, timeout=180)
        reply = self.server.request(f"/api/session/{self.id}/message?type=assistant&order=desc&limit=1")
        new = reply["data"]
        if not new or new[0]["id"] == self.last_message:
            raise RuntimeError("OpenCode session returned no new assistant message")
        item = new[0]
        self.last_message = item["id"]
        if item.get("error"):
            raise RuntimeError(f"OpenCode inference failed: {str(item['error'])[:250]}")
        if any(part["type"] == "tool" for part in item["content"]):
            raise RuntimeError("OpenCode used a tool outside the screening evidence protocol")
        tokens = item.get("tokens") or {}
        metrics.append({"seconds": round(time.monotonic() - started, 3),
                        "input_tokens": tokens.get("input"), "output_tokens": tokens.get("output"),
                        "session_id": self.id, "message_id": self.last_message})
        text = "".join(part["text"] for part in item["content"] if part["type"] == "text")
        return parse_answer(text)


class OpenCodeHarness:
    def __init__(self, out, model, endpoint, executable=None, context=65536, role_prompts=None,
                 provider_settings=None, model_body=None, credential_env=None,
                 provider_package="@opencode/ai/providers/openai-compatible"):
        self.state = out / "opencode"
        self.directory = self.state / "work"
        self.binary = executable or shutil.which("opencode") or str(Path.home() / ".opencode/bin/opencode")
        self.model = model
        self.model_endpoint = endpoint
        self.context = context
        self.role_prompts = ROLE_PROMPTS if role_prompts is None else role_prompts
        self.provider_settings = provider_settings or {"baseURL": endpoint, "apiKey": "local"}
        self.model_body = {"chat_template_kwargs": {"enable_thinking": False}} if model_body is None else model_body
        self.credential_env = credential_env
        self.provider_package = provider_package
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.password = secrets.token_urlsafe(32)
        self.auth = "Basic " + b64encode(f"opencode:{self.password}".encode()).decode()
        self.process = None

    def config(self):
        ref = f"{PROVIDER}/{self.model}"
        return {
            "model": ref,
            "providers": {
                PROVIDER: {"name": "Office template matching and screening", "package": self.provider_package,
                           "settings": self.provider_settings,
                           "models": {self.model: {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                                                   "limit": {"context": self.context, "output": 1800},
                                                   "body": {"temperature": 0.15,
                                                            "response_format": {"type": "json_object"},
                                                            **self.model_body}}}},
            },
            "agents": {role: {"mode": "primary", "model": ref, "system": prompt}
                       for role, prompt in self.role_prompts.items()},
            "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
            "policies": [
                {"action": "provider.use", "resource": "*", "effect": "deny"},
                {"action": "provider.use", "resource": PROVIDER, "effect": "allow"},
                *({"action": action, "resource": "*", "effect": "deny"}
                  for action in ("skill.use", "plugin.use", "mcp.use", "websearch.use")),
            ],
        }

    def __enter__(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self.directory / "opencode.json").write_text(json.dumps(self.config(), indent=2))
        env = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG", "LC_ALL") if k in os.environ}
        if self.credential_env:
            env[self.credential_env] = os.environ[self.credential_env]
        for name in ("CONFIG", "DATA", "CACHE", "STATE"):
            env[f"XDG_{name}_HOME"] = str(self.state / name.lower())
        env.update(OPENCODE_SERVER_PASSWORD=self.password, OPENCODE_DISABLE_AUTOUPDATE="1",
                   OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_FREE_MODELS="1",
                   OPENCODE_DISABLE_CLAUDE_CODE="1", OPENCODE_DISABLE_FILEWATCHER="1")
        log = self.state / "server.log"
        with log.open("ab") as handle:
            offset = handle.tell()
            self.process = subprocess.Popen([self.binary, "serve", "--hostname", "127.0.0.1", "--port", "0"],
                                            cwd=self.directory, env=env, stdin=subprocess.DEVNULL,
                                            stdout=handle, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            with log.open() as handle:
                handle.seek(offset)
                while self.process.poll() is None and time.monotonic() < deadline:
                    match = re.search(r"server listening on (http://127\.0\.0\.1:[1-9]\d*)", handle.read())
                    if match:
                        self.base = match[1]
                        self.version = self.request("/api/info")["version"]
                        return self
                    time.sleep(.1)
            raise RuntimeError(f"OpenCode server did not start. See {log}")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, exc_type, exc, tb):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def request(self, path, body=None, timeout=12):
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        request = Request(self.base + path, data=data, headers={"Authorization": self.auth, "Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                result = response.read()
                return json.loads(result) if result else None
        except HTTPError as error:
            detail = error.read(320).decode(errors="replace")
            raise RuntimeError(f"OpenCode {path.split('?')[0]} HTTP {error.code}: {detail}") from error

    @contextmanager
    def session(self, system):
        agent = next(role for role, prompt in self.role_prompts.items() if prompt == system)
        created = self.request("/api/session", {"title": agent, "agent": agent,
                                                "location": {"directory": str(self.directory)}})
        yield AgentSession(self, created["data"]["id"])
