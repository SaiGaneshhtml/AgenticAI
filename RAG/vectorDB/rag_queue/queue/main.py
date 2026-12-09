from .server import app
from fastapi import FastAPI
from dotenv import load_dotenv
from uvicorn import run

load_dotenv()

def main():
    run(app, host="0.0.0.0", port=8000)


main()

