# Memory in AI agents

An LLM does not remember anything by itself. Our code saves the information
and sends it to the model again.

There are two types of memory:

1. **Short-term memory (STM)**: remembers **this chat**.
2. **Long-term memory (LTM)**: remembers **across chats**.

## 1. Short-term memory

- It lasts for one conversation (one **thread**).
- It holds the messages of that conversation.
- A new thread starts empty.

Example: I say "I am building a chatbot". Later in the same chat I ask
"what am I building?", and it can answer.

## 2. Long-term memory

- It stays for days or longer, even in a new chat.
- It has three types.

| Type | Easy word to remember | What it stores | Example |
|---|---|---|---|
| **Factual** | **Who** | facts about the user | name, user ID, preferences |
| **Episodic** | **When** | things that happened before | "Yesterday we discussed my LangGraph project" |
| **Semantic** | **What** | general knowledge | "Delhi is the capital of India" |

Trick to remember: **F-E-S** = **Who, When, What**.

(Some books put user facts inside semantic memory, and add a type called
**procedural** memory: how to do a task.)

## Where I am now (chat.py)

- `MongoDBSaver` is a **checkpointer**. It saves the messages of a thread in MongoDB.
- `thread_id` (`chat-1`) says which conversation to load.
- This is **short-term memory**. It is still there after a restart because it is
  saved in the database, but another thread cannot see it.

**Next to learn:** long-term memory, using a LangGraph **Store**.

## Quick test

1. Which memory is lost when I start a new thread?
2. "My name is Sai" is which type?
3. "Last week we fixed a bug" is which type?

Answers: 1. short-term (the new thread cannot see it), 2. factual, 3. episodic.
