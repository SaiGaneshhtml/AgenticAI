from typing import Annotated
from typing_extensions import TypedDict
from dotenv import load_dotenv
from langgraph.graph import START, END, StateGraph
from langgraph.graph.message import add_messages
from langchain.chat_models import init_chat_model
load_dotenv()
#intigrate the llm with the graph
llm = init_chat_model("google_genai:gemini-3.5-flash-lite")


class State(TypedDict):
    messages: Annotated[list, add_messages]


def chat_bot(state: State):
    print("\n\nInside the bot.")
    # Invoke the LLM with the current messages in the state
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

#INITAL state
graph_builder = StateGraph(State)
# register the chat_bot function as a node in the graph
graph_builder.add_node("chat_bot", chat_bot)
graph_builder.add_edge(START, "chat_bot")
graph_builder.add_edge("chat_bot", END)

graph = graph_builder.compile()
#initial msg 
update_state = graph.invoke({"messages": ["Hello, this is Ganesh"]})

print("\n\nupdated_state:", update_state)