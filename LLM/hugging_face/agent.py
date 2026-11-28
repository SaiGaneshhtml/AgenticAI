"""
own_agent v1: a tiny Claude-Code-style agent.
You type a task -> Gemini plans step by step -> agent calls tools (make folder, write file)
-> the project appears inside ./workspace

pip install google-genai python-dotenv pydantic
.env (same folder):  GEMINI_API_KEY=your_key
"""
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

# ============================================================ 1. MODEL
load_dotenv()
MODEL_ID = "gemini-3.5-flash-lite"  # fast + cheap; change here if the name is retired
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

# ============================================================ 2. WORKSPACE (agent can only touch this folder)
WORKSPACE = Path("workspace").resolve()
os.makedirs(WORKSPACE, exist_ok=True)


def safe_path(rel: str) -> Path:
    """Block paths like ../../secret so the agent cannot leave the workspace."""
    p = (WORKSPACE / rel).resolve()
    if not p.is_relative_to(WORKSPACE):
        raise ValueError(f"'{rel}' is outside the workspace")
    return p


# ============================================================ 3. SCHEMA (one step the model can take)
class Step(BaseModel):
    thought: str = Field(..., description="Short reasoning for this step (CoT).")
    action: str = Field(..., description="One tool name, or 'finish' when the project is complete.")
    path: Optional[str] = Field(None, description="Relative path inside the workspace. null if not needed.")
    content: Optional[str] = Field(None, description="Full file content for write_file. null otherwise.")
    message: Optional[str] = Field(None, description="Final summary for the user when action is 'finish'.")


# ============================================================ 4. TOOLS (add a new feature = register a new tool)
@dataclass
class Tool:
    name: str
    description: str  # shown to the model, write it clearly
    fn: Callable[[Step], str]


TOOLS: dict[str, Tool] = {}


def register_tool(name: str, description: str):
    def deco(fn):
        TOOLS[name] = Tool(name, description, fn)
        return fn

    return deco


@register_tool("make_folder", "Create a folder (and parents). Uses: path.")
def make_folder(step: Step) -> str:
    if not step.path:
        return "ERROR: path is required"
    os.makedirs(safe_path(step.path), exist_ok=True)
    return f"folder created: {step.path}"


@register_tool("write_file", "Create or overwrite a file with full content. Uses: path, content.")
def write_file(step: Step) -> str:
    if not step.path:
        return "ERROR: path is required"
    p = safe_path(step.path)
    os.makedirs(p.parent, exist_ok=True)
    p.write_text(step.content or "", encoding="utf-8")
    return f"file written: {step.path} ({len(step.content or '')} chars)"


# Next features to add the same way:
# @register_tool("list_files", "List files in a folder. Uses: path.")
# @register_tool("read_file", "Read a file. Uses: path.")
# @register_tool("run_file", "Run a python file (ask the user y/n first). Uses: path.")


# ============================================================ 5. PROMPT + MODEL CALL
def system_prompt() -> str:
    tools = "\n".join(f"- {t.name}: {t.description}" for t in TOOLS.values())
    return f"""You are a coding agent that builds small projects by creating folders and files.
Do ONE action per step. Think briefly in "thought" first (plan, then act).
Rules:
1. Use relative paths only.
2. Create the project folder first, then write each file with its FULL content.
3. Keep projects small and simple (plain Python or plain HTML/JS, no extra installs).
4. When everything is written, use action "finish" and put a short "how to run" in "message".
5. The history shows earlier tasks and the files already written. If the new task refers to earlier work
   (e.g. "add a delete option"), update those existing files with write_file instead of starting a new project.

Tools:
{tools}
- finish: the project is complete (summary goes in "message")."""


def ask(history: list[str]) -> Step:
    config = types.GenerateContentConfig(
        system_instruction=system_prompt(),
        response_mime_type="application/json",
        response_schema=Step,
        temperature=0,
    )
    for attempt in range(4):
        try:
            resp = client.models.generate_content(model=MODEL_ID, contents="\n\n".join(history), config=config)
            return Step.model_validate_json(resp.text)
        except errors.ServerError:  # 503 = Google busy, wait and retry
            time.sleep(2 ** attempt)
        except (ValueError, ValidationError):
            continue
    raise RuntimeError("Model busy or returned invalid JSON, try again in a minute")


# ============================================================ 6. AGENT LOOP
MAX_HISTORY = 40  # keep the last N entries so the prompt does not grow forever


def run_agent(task: str, history: list[str], max_steps: int = 15):
    history.append(f"NEW TASK: {task}")  # history lives across tasks = remembers the current topic
    for n in range(1, max_steps + 1):
        del history[:-MAX_HISTORY]  # trim old entries
        step = ask(history)
        print(f"\n[{n}] 🤖 {step.thought}")

        if step.action == "finish":
            history.append(f"FINISHED: {step.message}")
            print(f"\n✅ {step.message}\n   Files are in: {WORKSPACE}\n")
            return

        tool = TOOLS.get(step.action)
        if not tool:
            result = f"ERROR: unknown action '{step.action}'. Use one of: {', '.join(TOOLS)}"
        else:
            try:
                result = tool.fn(step)
            except Exception as e:  # e.g. path outside workspace
                result = f"ERROR: {e}"
        print(f"    🔧 {step.action}({step.path}) -> {result}")
        entry = f"ACTION: {step.action} path={step.path}\nRESULT: {result}"
        if step.action == "write_file" and step.content:  # keep file content so later tasks can edit it
            entry += f"\nCONTENT:\n{step.content[:3000]}"
        history.append(entry)
    print("\n⚠️  Stopped: too many steps.\n")


if __name__ == "__main__":
    print(f"\n🛠️  Own Agent ready. Files go to: {WORKSPACE}")
    print("Example: build a simple todo list app in python")
    print("Then follow up: add a delete option   |   'new' = start a new topic   |   'exit' = quit\n")
    history: list[str] = []  # shared by all tasks in this session
    while True:
        task = input("task> ").strip()
        if task.lower() == "exit":
            break
        if task.lower() == "new":
            history.clear()
            print("🧹 History cleared. New topic.\n")
            continue
        if task:
            try:
                run_agent(task, history)
            except Exception as e:
                print(f"\n❌ Something went wrong: {str(e)[:300]}\n")