"""Game rules, survey aggregation, and a durable repository independent of Streamlit."""
import copy
import csv
import io
import json
import re
import secrets
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import Column, Integer, MetaData, String, Table, Text, UniqueConstraint, create_engine, event, select, update
from sqlalchemy.exc import IntegrityError


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", value).split())


def demo_game():
    questions = [
        ("Name something people do first when they get home.", [("Take off shoes", 34), ("Check their phone", 23), ("Get a snack", 18), ("Change clothes", 12), ("Watch TV", 8), ("Take a shower", 5)]),
        ("Name something you always forget to pack.", [("Toothbrush", 32), ("Phone charger", 27), ("Socks", 17), ("Sunscreen", 11), ("Headphones", 8), ("Pajamas", 5)]),
        ("Name a food people order for a party.", [("Pizza", 41), ("Biryani", 24), ("Sandwiches", 14), ("Burgers", 10), ("Samosas", 7), ("Cake", 4)]),
    ]
    return {"teams": [{"name": "Team Ember", "score": 0}, {"name": "Team Tide", "score": 0}], "active": 0,
            "round": 0, "bank": 0, "strikes": 0, "multiplier": 1, "awarded": False,
            "revealed": [], "feedback": None, "history": [], "demo": True,
            "questions": [{"id": f"q{i+1}", "text": text, "answers": [{"text": a, "points": p, "aliases": []} for a, p in answers], "respondents": 100} for i, (text, answers) in enumerate(questions)]}


MAX_TEAMS = 10


def configure_teams(original, names):
    """Resize a roster in slot order while retaining existing points."""
    names = [name.strip() for name in names]
    if not 2 <= len(names) <= MAX_TEAMS:
        raise ValueError(f"Choose between 2 and {MAX_TEAMS} teams.")
    if any(not normalize(name) or len(name) > 24 for name in names):
        raise ValueError("Give every team a name of 1–24 characters.")
    if len({normalize(name) for name in names}) != len(names):
        raise ValueError("Each team needs a different name.")
    if any(team["score"] for team in original["teams"][len(names):]):
        raise ValueError("A team with points cannot be removed. Keep it on the scoreboard.")
    state = copy.deepcopy(original)
    state["teams"] = [{"name": name, "score": original["teams"][i]["score"] if i < len(original["teams"]) else 0} for i, name in enumerate(names)]
    if state["active"] >= len(names):
        state["active"] = 0
    if state["teams"] != original["teams"]:
        # Old snapshots contain the old roster; undo must not drop newly added teams.
        state["history"] = []
    return state


def apply_action(original, action, payload=None):
    """Return a new state. Never trust hidden-answer or score data from a browser."""
    state = copy.deepcopy(original)
    payload = payload or {}
    q = state["questions"][state["round"]]
    if action == "undo":
        if state["history"]:
            previous = state["history"][-1]
            previous["history"] = state["history"][:-1]
            return previous
        return state
    old = copy.deepcopy(original)
    if action == "team":
        index = int(payload["team"])
        if not 0 <= index < len(state["teams"]):
            raise ValueError("Select a team on the scoreboard.")
        state["active"] = index
    elif action == "multiplier":
        if state["revealed"] or state["bank"] or state["awarded"]:
            raise ValueError("Choose a multiplier before revealing answers.")
        value = int(payload["value"])
        if value not in (1, 2, 3):
            raise ValueError("Multiplier must be 1, 2, or 3.")
        state["multiplier"] = value
    elif action in ("guess", "reveal", "strike"):
        if state["awarded"]:
            raise ValueError("This round is settled. Start the next round.")
        if action == "strike":
            index = None
        elif action == "reveal":
            index = int(payload["index"])
            if not 0 <= index < len(q["answers"]):
                raise ValueError("That answer does not exist.")
        else:
            guess = normalize(payload.get("guess", ""))
            if not guess:
                raise ValueError("Enter the team's answer.")
            index = next((i for i, a in enumerate(q["answers"]) if guess in {normalize(a["text"]), *(normalize(x) for x in a.get("aliases", []))}), None)
        if index in state["revealed"]:
            state["feedback"] = {"type": "repeat", "text": "Already on the board", "id": secrets.token_hex(6)}
        elif index is None:
            state["strikes"] = min(3, state["strikes"] + 1)
            state["feedback"] = {"type": "miss", "text": "Not on the board", "id": secrets.token_hex(6)}
        else:
            state["revealed"].append(index)
            state["bank"] += q["answers"][index]["points"] * state["multiplier"]
            state["feedback"] = {"type": "hit", "rank": index + 1, "text": q["answers"][index]["text"], "id": secrets.token_hex(6)}
    elif action == "award":
        if state["awarded"]:
            raise ValueError("Points have already been awarded.")
        state["teams"][state["active"]]["score"] += state["bank"]
        state["awarded"] = True
        state["feedback"] = {"type": "award", "text": "Round awarded", "id": secrets.token_hex(6)}
    elif action == "next":
        if state["round"] + 1 >= len(state["questions"]):
            raise ValueError("This is the final round. Add more questions in the studio.")
        if state["bank"] and not state["awarded"]:
            raise ValueError("Award the round points before moving on.")
        state.update(round=state["round"] + 1, revealed=[], bank=0, strikes=0, awarded=False, feedback=None)
    else:
        raise ValueError("Unknown game action.")
    # History is bounded and contains no recursive chains.
    old.pop("history", None)
    state["history"] = (original.get("history", []) + [old])[-20:]
    return state


def public_board(state, host=False):
    q = state["questions"][state["round"]]
    return {**{k: state[k] for k in ("teams", "active", "round", "bank", "strikes", "multiplier", "awarded", "feedback", "demo")},
            "question": q["text"], "respondents": q.get("respondents", 0), "totalRounds": len(state["questions"]),
            "answers": [{"text": a["text"] if i in state["revealed"] else "", "points": a["points"] if i in state["revealed"] else None, "revealed": i in state["revealed"]} for i, a in enumerate(q["answers"])],
            "host": host}


def aggregate(responses, question_id, aliases=None):
    aliases = {normalize(k): normalize(v) for k, v in (aliases or {}).items()}
    counts = Counter()
    for row in responses:
        text = normalize(row.get(question_id, ""))
        if text:
            counts[aliases.get(text, text)] += 1
    return [{"answer": answer, "count": count} for answer, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]


def parse_csv(content, question_ids):
    """Accept wide format: one respondent per row, q1/q2/... columns."""
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    if not reader.fieldnames or not set(question_ids).intersection(reader.fieldnames):
        raise ValueError("CSV needs at least one question column: " + ", ".join(question_ids))
    rows = []
    for row in reader:
        if len(rows) >= 20000:
            raise ValueError("Import at most 20,000 respondents at a time.")
        values = {qid: str(row.get(qid) or "").strip() for qid in question_ids}
        if any(len(v) > 120 for v in values.values()):
            raise ValueError("Answers must be 120 characters or fewer.")
        if any(values.values()):
            rows.append(values)
    if not rows:
        raise ValueError("The CSV has no answers.")
    return rows


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, url):
        self.engine = create_engine(url, pool_pre_ping=True, **({"connect_args": {"timeout": 30, "check_same_thread": False}} if url.startswith("sqlite") else {}))
        if url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def sqlite_settings(connection, _):
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA busy_timeout=30000")
        meta = MetaData()
        self.events = Table("events", meta, Column("code", String(12), primary_key=True), Column("state", Text, nullable=False), Column("version", Integer, nullable=False), Column("survey_open", Integer, nullable=False))
        self.responses = Table("responses", meta, Column("id", String(48), primary_key=True), Column("event", String(12), nullable=False), Column("participant", String(80), nullable=False), Column("answers", Text, nullable=False), Column("created", String(40)), UniqueConstraint("event", "participant"))
        meta.create_all(self.engine)

    def create(self):
        code = secrets.token_hex(3).upper()
        with self.engine.begin() as conn:
            conn.execute(self.events.insert().values(code=code, state=json.dumps(demo_game()), version=0, survey_open=1))
        return code

    def get(self, code):
        with self.engine.connect() as conn:
            row = conn.execute(select(self.events).where(self.events.c.code == code.upper())).mappings().first()
        if row is None:
            raise ValueError("Event not found. Check the event code.")
        return json.loads(row["state"]), row["version"], bool(row["survey_open"])

    def save(self, code, state, version, survey_open=None):
        values = {"state": json.dumps(state), "version": version + 1}
        if survey_open is not None:
            values["survey_open"] = int(survey_open)
        with self.engine.begin() as conn:
            if self.engine.dialect.name == "sqlite":
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            current = conn.execute(select(self.events).where(self.events.c.code == code).with_for_update()).mappings().first()
            if current is None or current["version"] != version:
                raise Conflict("Another host changed this event. Refresh and try again.")
            existing = json.loads(current["state"])
            schema = lambda s: [(q["id"], q["text"]) for q in s["questions"]]
            if schema(existing) != schema(state) and conn.execute(select(self.responses.c.id).where(self.responses.c.event == code).limit(1)).first():
                raise ValueError("Questions are locked because responses have arrived. Create a new event.")
            result = conn.execute(update(self.events).where(self.events.c.code == code, self.events.c.version == version).values(**values))
            if result.rowcount != 1:
                raise Conflict("Another host changed this event. Refresh and try again.")

    def submit(self, code, participant, answers, question_version=None):
        # Lock the event row so closing the survey and saving a response are ordered.
        try:
            with self.engine.begin() as conn:
                if self.engine.dialect.name == "sqlite":
                    conn.exec_driver_sql("BEGIN IMMEDIATE")
                row = conn.execute(select(self.events).where(self.events.c.code == code).with_for_update()).mappings().first()
                if not row or not row["survey_open"]:
                    raise ValueError("This survey is closed.")
                state = json.loads(row["state"])
                ids = [q["id"] for q in state["questions"]]
                if question_version is not None and question_version != [(q["id"], q["text"]) for q in state["questions"]]:
                    raise ValueError("The questions changed. Refresh before submitting.")
                if set(answers) != set(ids) or any(not normalize(a) or len(a) > 120 for a in answers.values()):
                    raise ValueError("Please answer every question with 1–120 characters.")
                conn.execute(self.responses.insert().values(id=secrets.token_hex(16), event=code, participant=participant, answers=json.dumps(answers), created=datetime.now(timezone.utc).isoformat()))
            return True
        except IntegrityError:
            return False

    def list_responses(self, code):
        with self.engine.connect() as conn:
            return [json.loads(r[0]) for r in conn.execute(select(self.responses.c.answers).where(self.responses.c.event == code))]

    def import_rows(self, code, rows, fingerprint):
        """An identical file is idempotent; the entire batch commits atomically."""
        with self.engine.begin() as conn:
            if self.engine.dialect.name == "sqlite":
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            event_row = conn.execute(select(self.events).where(self.events.c.code == code).with_for_update()).mappings().first()
            if not event_row or not event_row["survey_open"]:
                raise ValueError("Reopen the survey before importing responses.")
            marker = f"import-{fingerprint}-0"
            if conn.execute(select(self.responses.c.id).where(self.responses.c.event == code, self.responses.c.participant == marker)).first():
                return 0
            conn.execute(self.responses.insert(), [{"id": secrets.token_hex(16), "event": code, "participant": f"import-{fingerprint}-{i}", "answers": json.dumps(row), "created": datetime.now(timezone.utc).isoformat()} for i, row in enumerate(rows)])
            return len(rows)
