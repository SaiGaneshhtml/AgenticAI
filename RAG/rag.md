# RAG (Retrieval-Augmented Generation)

## Problem it solves
LLMs are trained on publicly available data, not on our private data.

Example: a law firm has a case with 1000 pages of documents. Instead of people
reading everything, we want an LLM to answer questions about those documents.
But the LLM has never seen them. RAG fixes this.

## Approach 1: Put all the data in the prompt (naive approach)
- Take all the text, put it in the system prompt, and send it to the LLM.
- The user chats with the LLM, and it answers because the context is in the prompt.

Problems:
1. Heavy token usage (and it may not even fit in the context window)
2. Because of the heavy token usage, it becomes very expensive

## Approach 2: Indexing + Retrieval (this is RAG)

### Phase 1: Indexing (done once, ahead of time)
1. Split the data into chunks
2. Convert each chunk into a vector embedding (using an embedding model)
3. Store the vectors in a vector DB, along with the original chunk text and metadata

### Phase 2: Retrieval (done on every user query)
1. Convert the user's query into an embedding (same model as indexing)
2. Search the vector DB for the most similar chunks
3. Send the query + the relevant chunks to the LLM as a prompt
4. The LLM answers using only that relevant context

## Summary
Only the query + the relevant chunks go to the LLM, not the whole data.
This means fewer tokens, lower cost, and better answers.



![alt text](image.png)