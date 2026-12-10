from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from langgraph.graph.graph import Graph

class State(TypedDict):
    messages: Annotated[list, add_messages]


graph_builder = stateGraph (State)