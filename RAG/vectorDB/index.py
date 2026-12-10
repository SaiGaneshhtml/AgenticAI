from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader

pdf_path = Path(__file__).parent / "python.pdf"# pdf file path

loader = PyPDFLoader(file_path=str(pdf_path))
pages = loader.load()
print(pages[13])# here we can add page it can show us info in terminal
