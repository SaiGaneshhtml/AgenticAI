"""
Weather agent: Google Gemini API + Pydantic structured I/O + CoT few-shot + tool.

Flow (if-conditions decide the output):
  user text -> ANALYSE (CoT, 11 examples) -> not weather?  -> out_of_scope reply (no tool, no 2nd model call)
                                          -> no place?     -> need_input reply (ask city/village)
                                          -> place found   -> PLAN -> SEARCH (tool) -> OUTPUT

pip install google-genai python-dotenv pydantic requests

Put your key in a .env file next to this script (never in the code):
    GEMINI_API_KEY=your_key_here
"""
import json
import os
from dataclasses import dataclass
from typing import Callable, Literal, Optional, TypeVar

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError
import time
from google.genai import errors
# ============================================================ 1. MODEL  (change MODEL_ID to swap model)
load_dotenv()                                    # reads the .env file
MODEL_ID = "gemini-3.5-flash-lite"
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


# ============================================================ 2. TOOLS  (register a tool -> model can use it)
@dataclass
class Tool:
    name: str
    description: str  # this text is shown to the model, so write it clearly
    fn: Callable[[str], dict]


TOOLS: dict[str, Tool] = {}


def register_tool(name: str, description: str):
    def deco(fn):
        TOOLS[name] = Tool(name, description, fn)
        return fn

    return deco


WMO = {0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
       51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
       65: "heavy rain", 80: "rain showers", 81: "rain showers", 82: "violent rain showers", 95: "thunderstorm"}


@register_tool("get_weather", "Current weather for a city or village. Input: place name.")
def get_weather(place: str) -> dict:
    try:
        geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                           params={"name": place, "count": 1}, timeout=10).json()
        if not geo.get("results"):
            return {"error": f"'{place}' not found, try the nearest town"}
        g = geo["results"][0]
        w = requests.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={
            "latitude": g["latitude"], "longitude": g["longitude"],
            "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code"}).json()["current"]
        return {"place": g["name"], "region": g.get("admin1"),
                "condition": WMO.get(w["weather_code"], "unknown"),
                "temp_c": w["temperature_2m"], "humidity": w["relative_humidity_2m"],
                "rain_mm": w["precipitation"]}
    except requests.RequestException as e:
        return {"error": f"weather service unreachable: {e}"}


# To add another tool later:
# @register_tool("get_forecast", "Next 3 days forecast for a place. Input: place name.")
# def get_forecast(place: str) -> dict: ...


# ============================================================ 3. SCHEMAS (Pydantic, every field has a description)
class AgentRequest(BaseModel):
    """What goes INTO the agent."""
    text: str = Field(..., description="REQUIRED. The user's message, e.g. 'weather in Hyderabad'.")
    content: Optional[str] = Field(None, description="OPTIONAL. Extra context, e.g. earlier chat or notes.")
    input: Optional[str] = Field(None, description="OPTIONAL. Place name given directly (city or village). Overrides place found in text.")
    tool: Optional[str] = Field(None, description="OPTIONAL. Force a tool by name. If empty the model picks one.")


class Analysis(BaseModel):
    """Model's CoT decision (step 1)."""
    reasoning: list[str] = Field(..., description="Step-by-step thinking (CoT) done BEFORE the decision.")
    related: bool = Field(..., description="True only if the message is about weather (temperature, rain, umbrella, clothes for weather...).")
    place: Optional[str] = Field(None, description="City or village named in the message. null if none.")
    tool: Optional[str] = Field(None, description="Tool name to call. null if not related.")
    plan: list[str] = Field(..., description="2-3 short steps the agent will take.")


class FinalText(BaseModel):
    """Model's answer after the tool result (step 3)."""
    output: str = Field(..., description="Answer in max 2 sentences, using ONLY the tool data.")
    follow_up: Optional[str] = Field(None, description="Short question to continue the chat. null if not needed.")


class SearchResult(BaseModel):
    tool: str = Field(..., description="Tool that was called.")
    query: str = Field(..., description="Argument sent to the tool.")
    result: dict = Field(..., description="Raw tool data.")


class AgentResponse(BaseModel):
    """What comes OUT of the agent."""
    status: Literal["ok", "out_of_scope", "need_input", "error"] = Field(..., description="Which if-branch produced this reply.")
    plan: list[str] = Field(default_factory=list, description="Steps the agent took.")
    search: Optional[SearchResult] = Field(None, description="Tool call + data. null when no tool was used.")
    output: str = Field(..., description="Final text shown to the user.")
    follow_up: Optional[str] = Field(None, description="Suggested next question.")


# ============================================================ 4. PARSING (text -> JSON -> Pydantic, retry)
T = TypeVar("T", bound=BaseModel)


def ask(schema: type[T], system: str, user: str, retries: int = 1) -> T:
    # Gemini enforces the Pydantic schema itself (response_schema), so output is already JSON.
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0,
    )
    for attempt in range(4):
        try:
            resp = client.models.generate_content(model=MODEL_ID, contents=user, config=config)
            return schema.model_validate_json(resp.text)
        except errors.ServerError:        # 503 = Google is busy
            time.sleep(2 ** attempt)      # wait 1s, 2s, 4s, 8s, then try again
        except (ValueError, ValidationError):
            continue
    raise RuntimeError("Model busy or returned invalid JSON, try again in a minute")


def fields_help(schema: type[BaseModel]) -> str:
    props = schema.model_json_schema()["properties"]
    return "\n".join(f'- "{k}": {v.get("description", "")}' for k, v in props.items())


# ============================================================ 5. CoT PROMPTS (11 examples: analyse, then decide)
def ex(text, reasoning, related, place, plan) -> tuple[str, Analysis]:
    return text, Analysis(reasoning=reasoning, related=related, place=place,
                          tool="get_weather" if related else None, plan=plan)


EXAMPLES = [
    ex("weather in Hyderabad",
       ["Asks about weather", "Place is Hyderabad", "get_weather fits"],
       True, "Hyderabad", ["Read place", "Call get_weather", "Answer with tip"]),
    ex("how is the weather in Samathapuri village today",
       ["Asks about weather", "Place is a village: Samathapuri", "get_weather works for villages"],
       True, "Samathapuri", ["Read village name", "Call get_weather", "Answer with tip"]),
    ex("what is the time now",
       ["Asks for time", "Time is not weather", "Out of domain, no tool"],
       False, None, ["Detect topic", "Skip tools", "Reply with scope message"]),
    ex("tell me a joke",
       ["Asks for a joke", "Not weather", "Out of domain"],
       False, None, ["Detect topic", "Skip tools", "Reply with scope message"]),
    ex("should I carry an umbrella?",
       ["Umbrella depends on rain, so weather related", "No place in the message", "Place stays null, agent reuses last place"],
       True, None, ["Reuse last place", "Call get_weather", "Answer about rain"]),
    ex("is it hot in Mumbai",
       ["Asks about heat, weather related", "Place is Mumbai", "get_weather fits"],
       True, "Mumbai", ["Read place", "Call get_weather", "Compare temperature"]),
    ex("2 + 2",
       ["Maths question", "Not weather", "Out of domain"],
       False, None, ["Detect topic", "Skip tools", "Reply with scope message"]),
    ex("weather",
       ["Asks about weather", "No place given", "Place null, agent must ask for it"],
       True, None, ["Notice missing place", "Ask for city or village"]),
    ex("latest iPhone price",
       ["Asks about a product price", "Not weather", "Out of domain"],
       False, None, ["Detect topic", "Skip tools", "Reply with scope message"]),
    ex("will it rain in Manali",
       ["Asks about rain, weather related", "Place is Manali", "get_weather gives current rain data"],
       True, "Manali", ["Read place", "Call get_weather", "Answer about rain"]),
    ex("hi",
       ["Greeting only", "No weather question", "Treat as out of domain"],
       False, None, ["Detect topic", "Skip tools", "Reply with scope message"]),
]


def analyse_prompt() -> str:
    tools = "\n".join(f"- {t.name}: {t.description}" for t in TOOLS.values())
    shots = "\n\n".join(f'Input: "{t}"\nOutput: {a.model_dump_json()}' for t, a in EXAMPLES)
    return f"""You are the router of a WEATHER-ONLY assistant.
Think step by step in "reasoning" BEFORE deciding:
1. What is the user asking?  2. Is it about weather?  3. Is a city or village named?  4. Which tool?
Anything not about weather (time, jokes, maths, prices, coding...) is related=false.
Reply with ONE JSON object only, no other text.

Tools:
{tools}

JSON fields:
{fields_help(Analysis)}

Examples:
{shots}"""


OUTPUT_PROMPT = f"""You write the final reply of a weather assistant.
Use ONLY the tool data given. Do not invent numbers. Max 2 sentences, then one short follow-up question.
Reply with ONE JSON object only.

JSON fields:
{fields_help(FinalText)}"""

OUT_OF_SCOPE = "I only help with weather. Send a city or village name, like 'weather in Hyderabad'."
NEED_PLACE = "Which city or village?"


# ============================================================ 6. AGENT (if-conditions = the chat flow)
class WeatherAgent:
    def __init__(self):
        self.last_place: Optional[str] = None  # memory for follow-ups like "umbrella?"

    def run(self, req: AgentRequest) -> AgentResponse:
        user = f'Input: "{req.text}"'
        if req.content:
            user += f"\nContext: {req.content}"
        if self.last_place:
            user += f"\nLast place: {self.last_place}"
        user += "\nOutput:"
        a = ask(Analysis, analyse_prompt(), user)

        # IF not weather -> plain reply, no tool, no 2nd model call
        if not a.related:
            return AgentResponse(status="out_of_scope", plan=a.plan, output=OUT_OF_SCOPE)

        # IF no place -> ask for it
        place = req.input or a.place or self.last_place
        if not place:
            return AgentResponse(status="need_input", plan=a.plan, output=NEED_PLACE)

        # IF tool unknown -> error
        tool_name = req.tool or a.tool or "get_weather"
        if tool_name not in TOOLS:
            return AgentResponse(status="error", plan=a.plan, output=f"Unknown tool '{tool_name}'.")

        # SEARCH
        data = TOOLS[tool_name].fn(place)
        search = SearchResult(tool=tool_name, query=place, result=data)
        if "error" in data:
            return AgentResponse(status="error", plan=a.plan, search=search, output=data["error"])

        # OUTPUT
        self.last_place = place
        f = ask(FinalText, OUTPUT_PROMPT, f'User asked: "{req.text}"\nTool data: {json.dumps(data)}\nOutput:')
        return AgentResponse(status="ok", plan=a.plan, search=search, output=f.output, follow_up=f.follow_up)


SHOW_STEPS = False  # True = also print PLAN and SEARCH under each reply
GREETING = "🌎 Agent: Hi! How can I help you find the current temperature of any place on Earth?"


def show(r: AgentResponse):
    if SHOW_STEPS:
        print(f"\n[{r.status}]")
        for i, s in enumerate(r.plan, 1):
            print(f"  plan {i}. {s}")
        if r.search:
            print(f"  search: {r.search.tool}({r.search.query}) -> {r.search.result}")
    print(f"\n🌎 Agent: {r.output}")
    if r.follow_up:
        print(f"   {r.follow_up}")
    print()


if __name__ == "__main__":
    agent = WeatherAgent()
    print(f"\n{GREETING}  (type 'exit' to quit)\n")
    while True:
        text = input("you> ").strip()
        if text.lower() == "exit":
            break
        if text:
            try:
                show(agent.run(AgentRequest(text=text)))
            except Exception as e:  # API/network errors should not kill the chat
                print(f"\n🌎 Agent: Sorry, something went wrong: {str(e)[:300]}\n")
