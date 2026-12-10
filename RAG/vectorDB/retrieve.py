import re
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import models

load_dotenv()

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

vector_store = QdrantVectorStore.from_existing_collection(
    embedding=embeddings,
    url="http://localhost:6333",
    collection_name="python_pdf",
)

primary = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", timeout=30, max_retries=3)
backup = ChatGoogleGenerativeAI(model="gemini-3.1-flash-lite", timeout=30, max_retries=3)
llm = primary.with_fallbacks([backup])

print("Ask questions about the PDF. Type 'exit' to quit.")

while True:
    question = input("\nYou: ").strip()
    if question.lower() in ("exit", "quit"):
        break
    if not question:
        continue

    try:
        print("Searching PDF...", flush=True)

        # If a page number is asked, search only that page
        page_filter = None
        k = 4
        match = re.search(r"page\s*(?:no\.?|number)?\s*(\d+)", question, re.IGNORECASE)
        if match:
            k = 10
            page_filter = models.Filter(must=[
                models.FieldCondition(
                    key="metadata.page_label",
                    match=models.MatchValue(value=match.group(1)),
                )
            ])

        docs = vector_store.similarity_search(question, k=k, filter=page_filter)

        if not docs:
            print("\nAI: No text found for that page.")
            continue

        info = docs[0].metadata
        context = "\n\n".join(
            f"[Page {d.metadata['page_label']}]\n{d.page_content}" for d in docs
        )

        SYSTEM_PROMPT = f"""You are a helpful AI assistant that answers questions about a PDF.

Rules:
1. Answer only from the book details and context below. Do not use outside knowledge.
2. Use simple, clear language.
3. Include a short code example if the context has one.
4. Give the page number only when the answer comes from page content, not from the book title or page count..
5. If asked about the topics on a page, summarize the headings and content of that page.
6. For opinion questions, such as the book's difficulty level, you may judge from the context, but say it is your estimate. Otherwise, if the answer is not there, say "Not found in the PDF.""

Book title: {info.get('title')}
Total PDF pages: {info.get('total_pages')}

Context:
{context}
"""

        print("Generating answer...", flush=True)
        messages = [("system", SYSTEM_PROMPT), ("human", question)]

        for attempt in range(3):
            try:
                response = llm.invoke(messages)
                print(f"\nAI: {response.text}")
                break
            except Exception as e:
                if attempt == 2:
                    raise
                wait = 5 * (attempt + 1)
                print(f"Model call failed: {e}\nRetrying in {wait}s...")
                time.sleep(wait)

    except Exception as e:
        print(f"\nError: {e}")