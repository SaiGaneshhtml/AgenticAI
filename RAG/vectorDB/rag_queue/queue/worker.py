import asyncio
from pathlib import Path

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore


load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")


async def answer_query(query: str) -> dict:
    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

    vector_store = QdrantVectorStore.from_existing_collection(
        embedding=embeddings,
        url="http://localhost:6333",
        collection_name="python_pdf",
    )

    search_results = await vector_store.asimilarity_search(query, k=4)

    if not search_results:
        return {
            "answer": "Not found in the PDF.",
            "search_results": [],
            "context": "",
        }

    context = "\n\n".join(
        f"[Page {document.metadata.get('page_label', 'unknown')}]\n{document.page_content}"
        for document in search_results
    )

    system_prompt = f"""You are a helpful RAG assistant.
Answer the user's question only from the PDF context below.
If the answer is not in the context, say exactly: "Not found in the PDF."
Keep the answer clear and short.
Include the relevant page number when the answer comes from the PDF.

PDF context:
{context}
"""

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        timeout=30,
        max_retries=3,
    )

    response = await llm.ainvoke([
        ("system", system_prompt),
        ("human", query),
    ])

    result = {
        "answer": response.text,
        "search_results": [
            {
                "page": document.metadata.get("page_label", "unknown"),
                "content": document.page_content,
            }
            for document in search_results
        ],
        "context": context,
    }

    print(result["answer"])
    return result


def process_query(query: str) -> dict:
    """RQ worker entry point."""
    return asyncio.run(answer_query(query))