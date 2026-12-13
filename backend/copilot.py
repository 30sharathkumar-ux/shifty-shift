import re
from datetime import date, timedelta
from decimal import Decimal as D
from typing import Literal, TypedDict

from fastapi import APIRouter
from langgraph.graph import END, START, StateGraph
from pydantic import Field, ValidationError

from . import db
from .finance import budget, totals
from .insights import Projection, Scenario, simulate
from .models import Model, Money, State


class Question(Model):
    text: str = Field(min_length=1, max_length=500)
    language: Literal["English", "Kannada"]


class Draft(Model):
    kind: Literal["work", "income", "household"]
    amount: Money | None = None
    day: date | None = None
    source: str | None = None
    label: str | None = None


class Answer(Model):
    tool: str
    reply: str
    draft: Draft | None = None
    scenario: Projection | None = None


class Context(TypedDict, total=False):
    question: Question
    state: State
    route: str
    answer: Answer


def supervisor(ctx: Context):
    q = ctx["question"].text.lower()
    route = "clarify"
    if re.search("otp|pin\\b|transfer|withdraw|invest|password", q):
        route = "clarify"
    elif re.search("what if|%|scenario|falls|ಇಳಿಕೆ", q):
        route = "scenario"
    elif re.search("spent|earned|add |record |ಖರ್ಚು|ಗಳಿಸಿದೆ", q):
        route = "draft"
    elif re.search("rent|spend|budget|ಬಾಡಿಗೆ|agutta", q):
        route = "budget"
    elif re.search("income|earn|net|ಆದಾಯ", q):
        route = "income"
    return {"route": route}


def extract(q: str, s: State) -> Draft | None:
    if len(re.findall(r"earned|spent|ಖರ್ಚು|ಗಳಿಸಿದೆ", q)) > 1:
        return None
    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b", q)
    nums = re.findall(
        r"-?\d+(?:\.\d+)?", re.sub(r"\d{4}-\d\d-\d\d", "", q.replace(",", ""))
    )
    days = [
        s.today - timedelta(days=i)
        for i, words in enumerate(("today|ಇಂದು", "yesterday|ನಿನ್ನೆ"))
        if re.search(words, q)
    ]
    days.extend(date.fromisoformat(x) for x in dates)
    income = bool(re.search("earned|income|ಗಳಿಸಿದೆ", q))
    sources = [x for x in s.profile.sources if x.lower() in q]
    label = next(
        (
            label
            for pattern, label in [
                ("petrol|fuel|ಪೆಟ್ರೋಲ್", "Fuel"),
                ("food|meal|ಊಟ", "Food"),
                ("repair", "Repairs"),
            ]
            if re.search(pattern, q)
        ),
        None,
    )
    return Draft(
        kind="income" if income else "household" if label == "Food" else "work",
        amount=nums[0] if len(nums) == 1 else None,
        day=days[0] if len(days) == 1 else None,
        source=sources[0] if income and len(sources) == 1 else None,
        label="Shift" if income else label,
    )


def respond(ctx: Context):
    q = ctx["question"]
    text = q.text.lower()
    s = ctx["state"]
    kn = q.language == "Kannada"
    tool = ctx["route"]

    def result(en, ka, **kw):
        return {"answer": Answer(tool=tool, reply=ka if kn else en, **kw)}

    try:
        if tool == "draft":
            draft = extract(text, s)
            if draft:
                return result(
                    "Check amount, date, category and source. Fill missing details before confirming. Nothing saved.",
                    "ಮೊತ್ತ, ದಿನಾಂಕ ಮತ್ತು ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ. ಇನ್ನೂ ಉಳಿಸಿಲ್ಲ.",
                    draft=draft,
                )
        if tool == "income":
            t = totals(s.entries, s.today)
            if t.sources:
                math = f"₹{t.gross} − ₹{t.deductions} − ₹{t.work} = ₹{t.net}"
                return result(
                    "Last 7 days, gross less deductions and recorded work costs. "
                    + math,
                    "ಕಳೆದ 7 ದಿನಗಳ ಆದಾಯದಿಂದ ಕಡಿತ ಮತ್ತು ಕೆಲಸದ ವೆಚ್ಚ ಕಳೆದರೆ " + math,
                )
        if tool == "budget":
            b = budget(s)
            if b.safe is not None:
                math = f"₹{s.plan.cash} + ₹{b.income} − ₹{b.essentials} − ₹{s.plan.reserve} = ₹{b.safe}"
                return result(
                    "I can only estimate the next 7 days. Cash + expected income − listed bills − reserve. "
                    + math
                    + ". Check bill dates and when income arrives.",
                    "ಮುಂದಿನ 7 ದಿನಗಳ ಅಂದಾಜು ಮಾತ್ರ. ಕೈಯಲ್ಲಿರುವ ಹಣ + ನಿರೀಕ್ಷಿತ ಆದಾಯ − ಬಿಲ್‌ಗಳು − ಉಳಿತಾಯ. "
                    + math
                    + ". ಹಣ ಬರುವ ದಿನ ಮತ್ತು ಬಾಡಿಗೆ ದಿನ ಪರಿಶೀಲಿಸಿ.",
                )
        if tool == "scenario":
            values = re.findall(r"(?<![\d.-])(\d+(?:\.\d+)?)\s*%", text)
            if (
                len(values) == 1
                and re.search("drop|fall|down|decrease|ಇಳಿಕೆ", text)
                and not re.search("month|year|increase|rise", text)
            ):
                p = simulate(s, Scenario(drop=D(values[0])))
                if p.hypothetical.safe is not None:
                    math = f"{values[0]}% · ₹{p.baseline.safe} → ₹{p.hypothetical.safe}"
                    return result(
                        "Hypothetical 7-day drop, after bills and reserve. " + math,
                        "ಮುಂದಿನ 7 ದಿನಗಳ ಆದಾಯ ಇಳಿಕೆಯ ಉದಾಹರಣೆ. ಬಿಲ್ ಮತ್ತು ಉಳಿತಾಯ ಕಳೆದ ನಂತರ " + math,
                        scenario=p,
                    )
    except (ValueError, ValidationError):
        pass
    return result(
        "I need more details. Check your plan and records, or try one suggested question at a time.",
        "ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಬೇಕು. ನಿಮ್ಮ ಯೋಜನೆ ಪರಿಶೀಲಿಸಿ ಅಥವಾ ಒಂದು ಪ್ರಶ್ನೆ ಕೇಳಿ.",
    )


graph = StateGraph(Context)
graph.add_node("supervisor", supervisor)
graph.add_edge(START, "supervisor")
for route in ["income", "budget", "scenario", "draft", "clarify"]:
    graph.add_node(route, respond)
    graph.add_edge(route, END)
graph.add_conditional_edges("supervisor", lambda ctx: ctx["route"])
assistant = graph.compile()
router = APIRouter(prefix="/api")


@router.post("/ask")
def ask(body: Question, ctx: db.WorkerContext) -> Answer:
    return assistant.invoke({"state": db.state(*ctx), "question": body})["answer"]
