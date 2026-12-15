import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from pymongo import MongoClient
from pymongo.errors import PyMongoError


load_dotenv(Path(__file__).with_name(".env"))

# These defaults match langgraph_env/docker-compose.yml.
MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb://admin:admin@localhost:27017/?authSource=admin",
)
THREAD_ID = os.getenv("LANGGRAPH_THREAD_ID", "chat-1")

llm = init_chat_model("google_genai:gemini-3.5-flash-lite")


def chat_bot(state: MessagesState) -> dict[str, list]:
    response = llm.invoke(state["messages"])
    return {"messages": [response]}


builder = StateGraph(MessagesState)
builder.add_node("chat_bot", chat_bot)
builder.add_edge(START, "chat_bot")
builder.add_edge("chat_bot", END)


def main() -> None:
    client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
    try:
        # Fail early with a useful message if the MongoDB container is not running.
        client.admin.command("ping")
        checkpointer = MongoDBSaver(client, db_name="langgraph_chat")
        graph = builder.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}}

        print(f"Chat ready (thread: {THREAD_ID}). Type /history or /exit.")
        while True:
            try:
                user_text = input("\nYou: ").strip()
            except EOFError:
                break

            if user_text.lower() in {"/exit", "exit", "quit"}:
                break
            if not user_text:
                continue
            if user_text == "/history":
                snapshot = graph.get_state(config)
                messages = snapshot.values.get("messages", [])
                if not messages:
                    print("No saved messages for this thread yet.")
                else:
                    for message in messages:
                        message.pretty_print()
                continue

            print("\nAssistant: ", end="", flush=True)
            for chunk, metadata in graph.stream(
                {"messages": [HumanMessage(content=user_text)]},
                config=config,
                stream_mode="messages",
            ):
                if metadata.get("langgraph_node") == "chat_bot":
                    text = chunk.text
                    if text:
                        print(text, end="", flush=True)
            print()
    except PyMongoError as exc:
        raise SystemExit(
            "Could not connect to MongoDB. Start it with "
            "`docker compose up -d` from langgraph_env, then run chat.py again."
        ) from exc
    finally:
        client.close()


if __name__ == "__main__":
    main()
