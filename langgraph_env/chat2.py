import os
from pathlib import Path
from typing import TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph


# Load the key from this script's directory, even when run from elsewhere.
load_dotenv(Path(__file__).with_name(".env"))

if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
    raise RuntimeError(
        "Gemini API key not found. Add GOOGLE_API_KEY=... to langgraph_env/.env "
        "or set GEMINI_API_KEY in your environment."
    )


class State(TypedDict):
    query: str
    answer: str


# Flash-Lite is intended for fast, high-throughput responses.
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", temperature=0)


def answer_node(state: State) -> dict[str, str]:
    answer = ""
    # Stream tokens so the user sees the response as it is generated.
    for chunk in llm.stream(state["query"]):
        text = chunk.text or ""
        print(text, end="", flush=True)
        answer += text
    print()
    return {"answer": answer}


builder = StateGraph(State)
builder.add_node("answer", answer_node)
builder.add_edge(START, "answer")
builder.add_edge("answer", END)

graph = builder.compile()
graph.invoke({"query": "What is 5+5?", "answer": ""})
