"""Streamlit host desk, public pre-game survey, and read-only projector."""
import copy
import csv
import hashlib
import hmac
import io
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import pandas as pd
import qrcode
import streamlit as st
from streamlit.components.v1 import declare_component

from game import MAX_ANSWERS, MAX_QUESTIONS, MAX_TEAMS, Store, aggregate, apply_action, configure_teams, demo_game, fresh_timer, load_ranked_game, normalize, parse_csv, public_board, timer_due

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Survey Showdown", page_icon="⚡", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""<style>
.block-container{padding-top:1rem;padding-bottom:1rem;max-width:1600px}
header[data-testid="stHeader"]{background:transparent}
/* Native widgets keep Streamlit's selected light/dark theme. Never force a
   dark surface behind text whose colour comes from the user's theme. */
button[kind="primary"],button[data-testid="stBaseButton-primary"]{font-weight:600;background:#b83214;color:#ffffff;border-color:#b83214}
button[kind="primary"]:hover,button[data-testid="stBaseButton-primary"]:hover{background:#9f290f;color:#ffffff;border-color:#9f290f}
button[kind="primary"]:disabled,button[data-testid="stBaseButton-primary"]:disabled{background:#424a54;color:#ffffff;border-color:#424a54;opacity:1}
div[data-testid="stForm"]{border-color:rgba(128,128,128,.45);border-radius:18px;padding:24px}
@media(max-width:600px){.block-container{padding-left:1rem;padding-right:1rem}}
</style>""", unsafe_allow_html=True)


def setting(key, default=""):
    if os.getenv(key):
        return os.environ[key]
    try:
        return st.secrets.get(key, default)
    except FileNotFoundError:
        return default


@st.cache_resource
def repository(url):
    return Store(url)


(ROOT / "data").mkdir(exist_ok=True)
store = repository(setting("DATABASE_URL", f"sqlite:///{(ROOT / 'data' / 'showdown.db').as_posix()}"))
game_board = declare_component("showdown_board", path=str(ROOT / "frontend"))


def render_board(state, code, host=False):
    board = public_board(state, host=host)
    board["event"] = code
    value = game_board(board=board, key=f"board-{code}-{'host' if host else 'screen'}", default=None)
    return value


def survey(code):
    try:
        state, _, opened = store.get(code)
    except ValueError as error:
        st.error(str(error))
        return
    st.markdown("### ⚡ Survey Showdown")
    st.title("What would you say?")
    st.write("Help make the game. Give your first answer to each question, then watch the teams try to guess the crowd favourites.")
    st.caption(f"Event {code} · One answer per question · No name or email needed")
    token_key = f"participant-{code}"
    # A signed participant token survives refresh via the URL. It prevents accidental
    # resubmission, but is not an identity system (see README).
    token = st.query_params.get("p", "")
    signing_key = setting("SURVEY_SIGNING_KEY", setting("HOST_PASSWORD"))
    if not signing_key:
        st.error("The host needs to configure HOST_PASSWORD before collecting responses.")
        return
    def sign(raw):
        return hmac.new(signing_key.encode(), f"{code}:{raw}".encode(), hashlib.sha256).hexdigest()[:24]
    raw, _, sig = token.partition(".")
    if len(raw) != 32 or not hmac.compare_digest(sign(raw), sig):
        raw = secrets.token_hex(16)
        token = f"{raw}.{sign(raw)}"
        st.query_params["p"] = token
    st.session_state[token_key] = raw
    if st.session_state.get(f"sent-{code}"):
        st.success("Your answers are in. See you at the game!")
        return
    if not opened:
        st.info("The survey is closed. Time for the teams to guess!")
        return
    with st.form("audience-survey"):
        answers = {}
        for i, q in enumerate(state["questions"]):
            answers[q["id"]] = st.text_input(f"{i+1}. {q['text']}", max_chars=120, key=f"answer-{code}-{q['id']}")
        st.caption("Keep answers short. Your anonymous answers will be grouped and counted for the game. Keep this page's personal link private.")
        submitted = st.form_submit_button("Send my answers", type="primary", use_container_width=True)
    if submitted:
        try:
            ok = store.submit(code, raw, {k: v.strip() for k, v in answers.items()}, [(q["id"], q["text"]) for q in state["questions"]])
            st.session_state[f"sent-{code}"] = True
            st.success("Your answers are in. See you at the game!" if ok else "You've already sent your answers. Thank you!")
            st.rerun()
        except ValueError as error:
            st.error(str(error))


def projector(code):
    @st.fragment(run_every="1s")
    def screen():
        try:
            state, _, _ = store.tick(code)
            render_board(state, code)
        except ValueError as error:
            st.error(str(error))
    screen()


def host_login():
    password = setting("HOST_PASSWORD")
    if st.session_state.get("authenticated"):
        return True
    st.sidebar.markdown("### Host access")
    if not password:
        st.sidebar.info("Set HOST_PASSWORD in Streamlit secrets or launch with run_local.py. The board below is a private rehearsal.")
        return False
    with st.sidebar.form("host-login"):
        entered = st.text_input("Host password", type="password")
        pressed = st.form_submit_button("Open host desk", type="primary")
    if pressed:
        if time.time() < st.session_state.get("login-after", 0):
            st.sidebar.error("Wait a few seconds before trying again.")
        elif hmac.compare_digest(entered, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.session_state["login-after"] = time.time() + 3
            st.sidebar.error("That password doesn't match.")
    return False


def audience_tools(code, state, version, opened):
    st.title("Invite the crowd")
    st.write("Collect the survey before the game. Each participant answers all the questions once.")
    responses = store.list_responses(code)
    cols = st.columns(3)
    cols[0].metric("Responses", len(responses))
    cols[1].metric("Questions", len(state["questions"]))
    cols[2].metric("Survey", "Open" if opened else "Closed")
    if st.button("Close survey" if opened else "Reopen survey", type="primary"):
        store.save(code, state, version, survey_open=not opened)
        st.rerun()
    st.caption("Use Refresh counts to see new submissions; this page does not poll automatically.")
    st.button("Refresh counts")
    base = st.text_input("Public app URL", value=setting("PUBLIC_APP_URL"), placeholder="https://your-app.streamlit.app", key=f"base-{code}")
    if base:
        parts = urlsplit(base)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            st.error("Enter a complete http:// or https:// app URL.")
        else:
            clean = f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}"
            survey_url = clean + "/?" + urlencode({"mode": "survey", "event": code})
            screen_url = clean + "/?" + urlencode({"mode": "screen", "event": code})
            qr = qrcode.make(survey_url)
            buffer = io.BytesIO()
            qr.save(buffer, format="PNG")
            st.image(buffer.getvalue(), width=250)
            st.link_button("Open survey", survey_url)
            st.code(survey_url, language=None)
            st.download_button("Download survey QR", buffer.getvalue(), file_name=f"survey-{code}.png", mime="image/png")
            st.link_button("Open projector screen", screen_url)
            st.caption("Use the public app address for phones. localhost works only on this computer. The projector link has no host controls.")
    else:
        st.info("Enter the hosted app address to generate a QR code and projector link.")
    st.divider()
    st.subheader("Import responses from another form")
    st.write("For the 600-person event, you can also collect responses in a form service and import its CSV. Rename the question columns to the IDs below; keep one person per row.")
    template = io.StringIO()
    writer = csv.writer(template)
    writer.writerow([q["id"] for q in state["questions"]])
    st.download_button("Download CSV template", template.getvalue(), file_name="survey-template.csv", mime="text/csv")
    st.dataframe([{"Column": q["id"], "Question": q["text"]} for q in state["questions"]], hide_index=True, use_container_width=True)
    upload = st.file_uploader("Responses CSV", type="csv")
    if upload and st.button("Import CSV responses", disabled=not opened):
        try:
            raw = upload.getvalue()
            rows = parse_csv(raw.decode("utf-8-sig"), [q["id"] for q in state["questions"]])
            count = store.import_rows(code, rows, hashlib.sha256(raw).hexdigest()[:24])
            st.success(f"Imported {count} respondents." if count else "That exact file has already been imported.")
        except (ValueError, UnicodeDecodeError) as error:
            st.error(str(error))
    if responses:
        export = pd.DataFrame(responses).to_csv(index=False)
        st.download_button("Export collected responses", export, file_name=f"responses-{code}.csv", mime="text/csv")
    st.info("Before the event, rehearse on the hosting plan you will use. A 600-phone load has not been verified. For event hosting, set DATABASE_URL to a durable PostgreSQL database or use a persistent disk for SQLite.")


def studio(code, state, version, opened):
    st.title("Question studio")
    tab1, tab2, tab3 = st.tabs(["Questions & teams", "Review & publish rankings", "Import ready-made game"])
    responses = store.list_responses(code)
    with tab1:
        st.subheader("Your teams")
        count = st.number_input("Number of teams", min_value=2, max_value=MAX_TEAMS, value=len(state["teams"]), step=1, key=f"team-count-{code}")
        st.caption("Add up to 10 teams. Existing scores stay with their numbered team slots. Reducing the count removes teams from the end; teams with points cannot be removed. Saving a roster change clears undo history.")
        with st.form("questions"):
            columns = st.columns(2)
            names = []
            for i in range(int(count)):
                name = state["teams"][i]["name"] if i < len(state["teams"]) else f"Team {i+1}"
                names.append(columns[i % 2].text_input(f"Team {i+1} name", name, max_chars=24, key=f"team-name-{code}-{i}"))
            st.subheader("Survey questions")
            questions = st.text_area(f"One question per line · up to {MAX_QUESTIONS} questions", "\n".join(q["text"] for q in state["questions"]), height=200, disabled=bool(responses))
            st.caption("Questions lock after the first response. Create a new event to change them. Team names can be changed any time.")
            save = st.form_submit_button("Save questions and teams", type="primary")
        if save:
            texts = [x.strip() for x in questions.splitlines() if x.strip()]
            if not 1 <= len(texts) <= MAX_QUESTIONS or any(len(x) > 180 for x in texts):
                st.error(f"Enter 1–{MAX_QUESTIONS} questions, each under 180 characters.")
            else:
                changed = texts != [q["text"] for q in state["questions"]]
                if changed and (responses or state["revealed"] or state["round"] or any(t["score"] for t in state["teams"])):
                    st.error("Create a new event to change questions after collection or gameplay starts.")
                else:
                    draft = configure_teams(state, names)
                    if changed:
                        draft["questions"] = [{"id": f"q{i+1}", "text": text, "answers": [], "respondents": 0} for i, text in enumerate(texts)]
                        draft["demo"] = False
                        draft["history"] = []
                        draft["timer"] = fresh_timer()
                    store.save(code, draft, version)
                    st.rerun()
    with tab3:
        st.subheader("Upload questions, answers and points")
        st.write("Skip the audience poll. Upload one row per answer, repeating the question for each of its answers. Columns: question, answer, points, and optionally aliases (separated by semicolons).")
        template = (ROOT / "manual-questions-template.csv").read_text(encoding="utf-8")
        st.download_button("Download ready-made game CSV template", template, file_name="manual-questions-template.csv", mime="text/csv")
        st.caption(f"Up to {MAX_QUESTIONS} questions and {MAX_ANSWERS} answers per question. Highest points rank first; tied answers keep their CSV order. Save as CSV UTF-8 from Excel.")
        if responses:
            st.info("This event has audience responses. Create a new event to upload a ready-made game.")
        upload = st.file_uploader("Questions and ranked answers CSV", type="csv", key=f"manual-game-{code}", disabled=bool(responses))
        if upload:
            try:
                draft = load_ranked_game(state, upload.getvalue().decode("utf-8-sig"))
                preview = [{"Question": q["text"], "Rank": i+1, "Answer": a["text"], "Points": a["points"], "Accepted guesses": "; ".join(a["aliases"])} for q in draft["questions"] for i, a in enumerate(q["answers"])]
                st.dataframe(preview, hide_index=True, use_container_width=True)
                replace = st.checkbox("Replace current questions and reset scores", key=f"confirm-manual-{code}")
                if st.button("Import and start game", type="primary", disabled=not replace or bool(responses)):
                    store.save(code, draft, version, survey_open=False, require_no_responses=True)
                    st.session_state[f"manual-loaded-{code}"] = True
                    st.rerun()
            except (ValueError, UnicodeDecodeError) as error:
                st.error(str(error))
        if st.session_state.get(f"manual-loaded-{code}"):
            st.success("Your ready-made game is loaded. Select Game board in the sidebar to play.")
    with tab2:
        if not responses:
            st.info("Use Import ready-made game to upload questions with points directly. This review tab is for ranking collected audience responses.")
            return
        st.write("Group similar answers before publishing. Counts become points; only the top answers appear in the game. Ties are ordered alphabetically.")
        top = st.select_slider("Answers per board", options=[3, 4, 5, 6], value=6)
        drafts, valid = [], True
        for q in state["questions"]:
            with st.expander(f"{q['id']} · {q['text']}", expanded=True):
                grouping = st.text_area("Group similar answers · one pair per line, e.g. tv = television", key=f"groups-{code}-{q['id']}", height=100)
                aliases = {}
                for line in grouping.splitlines():
                    if not line.strip():
                        continue
                    if "=" not in line:
                        st.error("Each grouping needs = between the original and preferred answer.")
                        valid = False
                        continue
                    source, target = [normalize(x) for x in line.split("=", 1)]
                    if not source or not target:
                        valid = False
                        st.error("Both sides of a grouping need an answer.")
                    aliases[source] = target
                ranks = aggregate(responses, q["id"], aliases)
                count = sum(1 for row in responses if normalize(row.get(q["id"], "")))
                st.caption(f"{count} people answered · Edit spelling and labels below. Add accepted guesses separated by a semicolon.")
                initial = [{**r, "accepted guesses": "; ".join(k for k, v in aliases.items() if v == r["answer"])} for r in ranks]
                if not initial:
                    st.warning("This question has no responses. Add responses before publishing.")
                    valid = False
                    continue
                table = st.data_editor(pd.DataFrame(initial), hide_index=True, disabled=["count"], use_container_width=True,
                    column_config={"answer": st.column_config.TextColumn("Answer label", required=True, max_chars=80), "count": st.column_config.NumberColumn("Points", format="%d"), "accepted guesses": st.column_config.TextColumn("Other accepted guesses")},
                    key=f"review-{code}-{q['id']}-{hashlib.sha256((grouping+str(len(responses))).encode()).hexdigest()[:10]}")
                answers, seen = [], set()
                for original_row, row in zip(initial[:top], table.to_dict("records")[:top]):
                    text = str(row["answer"]).strip()
                    accepted = [x.strip() for x in str(row["accepted guesses"] or "").split(";") if x.strip()]
                    accepted.append(original_row["answer"])
                    names = {normalize(text), *(normalize(x) for x in accepted)}
                    if not normalize(text) or seen.intersection(names):
                        valid = False
                        st.error("Answer labels must be filled and guesses must match only one ranked answer.")
                    seen.update(names)
                    answers.append({"text": text, "points": int(row["count"]), "aliases": accepted})
                drafts.append({**q, "answers": answers, "respondents": count})
        has_game = bool(state["revealed"] or state["round"] or any(t["score"] for t in state["teams"]))
        consent = st.checkbox("Reset current game scores and start with these rankings") if has_game else True
        if opened:
            st.info("Close the survey in Audience & QR before publishing. This makes sure the rankings include the final submissions.")
        if st.button("Publish rankings & close survey", type="primary", disabled=opened or not valid or not consent):
            draft = copy.deepcopy(state)
            draft.update(questions=drafts, round=0, bank=0, strikes=0, multiplier=1, revealed=[], awarded=False, history=[], feedback=None, demo=False, timer=fresh_timer())
            for team in draft["teams"]:
                team["score"] = 0
            store.save(code, draft, version, survey_open=False)
            st.success("Rankings published. The survey is closed. Open Game board to play.")


def main():
    mode = st.query_params.get("mode", "host")
    code = st.query_params.get("event", "").upper().strip()
    if mode == "survey":
        survey(code)
        return
    if mode == "screen":
        projector(code)
        return
    st.sidebar.markdown("## ⚡ Survey Showdown")
    authenticated = host_login()
    if not authenticated:
        st.sidebar.caption("Open the sidebar to sign in. Rehearsal actions below stay in this session.")
        @st.fragment(run_every="1s")
        def rehearsal():
            demo = st.session_state.setdefault("demo", demo_game())
            if timer_due(demo):
                demo = apply_action(demo, "timer_expired", {"timer_id": demo["timer"]["id"]})
                st.session_state.demo = demo
            action = render_board(demo, "rehearsal", host=True)
            if action and action.get("id") != st.session_state.get("last-demo"):
                st.session_state["last-demo"] = action["id"]
                try:
                    st.session_state.demo = apply_action(demo, action["action"], action.get("payload"))
                    st.rerun()
                except ValueError as error:
                    st.warning(str(error))
        rehearsal()
        return
    with st.sidebar.expander("Event selection", expanded=not bool(code)):
        with st.form("open-event"):
            entered = st.text_input("Event code", code, max_chars=12)
            if st.form_submit_button("Open event"):
                try:
                    store.get(entered.upper().strip())
                    st.query_params["event"] = entered.upper().strip()
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
        if st.button("Create new event", type="primary"):
            st.query_params["event"] = store.create()
            st.rerun()
    if not code:
        st.title("Your next game starts here.")
        st.write("Open the sidebar and create an event. Add your questions, collect the crowd's answers, then bring the teams to the stage.")
        return
    try:
        state, version, opened = store.get(code)
    except ValueError as error:
        st.error(str(error))
        return
    st.sidebar.caption(f"EVENT {code}")
    page = st.sidebar.radio("Host desk", ["Game board", "Audience & QR", "Question studio"])
    st.sidebar.caption("Workflow: Questions → Survey → Review rankings → Play")
    if st.sidebar.button("Sign out"):
        st.session_state.authenticated = False
        st.rerun()
    try:
        if page == "Audience & QR":
            audience_tools(code, state, version, opened)
        elif page == "Question studio":
            studio(code, state, version, opened)
        elif not state["questions"][state["round"]]["answers"]:
            st.info("The answer board is empty. Collect responses and publish rankings in Question studio.")
        else:
            @st.fragment(run_every="1s")
            def live_board():
                try:
                    current, current_version, _ = store.tick(code)
                    action = render_board(current, code, host=True)
                    if action and action.get("id") != st.session_state.get(f"last-{code}"):
                        st.session_state[f"last-{code}"] = action["id"]
                        new_state = apply_action(current, action["action"], action.get("payload"))
                        store.save(code, new_state, current_version)
                        st.rerun()
                except (ValueError, KeyError, TypeError) as error:
                    st.warning(str(error))
            live_board()
    except (ValueError, KeyError, TypeError) as error:
        st.warning(str(error))


main()
