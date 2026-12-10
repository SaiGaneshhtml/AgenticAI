from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

response = llm.invoke([
    HumanMessage(
        content=[
            {
                "type": "text",
                "text": "What teams are playing in this image?",
            },
            {
                "type": "image_url",
                "image_url": "https://external-content.duckduckgo.com/iu/?u=https%3A%2F%2Foasis.opstatics.com%2Fcontent%2Fdam%2Foasis%2Fpage%2F2023%2Fna%2Foneplus-11%2Fspecs%2Fgreen-img.png&f=1&nofb=1&ipt=2cc3113eec3920e58d8a55d5b48f613500dd82dde049c889ea159926dea609b4&ipo=images",
            },
        ]
    )
])

if isinstance(response.content, list):
    text = "".join(
        block["text"]
        for block in response.content
        if isinstance(block, dict) and block.get("type") == "text"
    )
else:
    text = str(response.content)

print(text)