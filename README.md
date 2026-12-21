# Survey Showdown

A Streamlit survey guessing game for 2–10 teams. Collect anonymous audience answers **before** the event, review the rankings, then run the show with a host and projector screen.

## Open on this computer

Double-click **Start Game.cmd** and open **http://localhost:8501**. The launcher prints the host password; the same password is saved privately in `data/host_password.txt`. Expand the sidebar to sign in. The app is already running locally if this was just created for you.

Dependencies have been installed in `.deps` on this PC. The launcher uses the embedded Python already installed in the Music workspace. On another computer, install Python 3.11+ and run:

```powershell
python -m pip install -r requirements.txt
python run_local.py
```

The launcher creates a password if `HOST_PASSWORD` is not set. For direct hosting with Streamlit, set that secret yourself and run `streamlit run app.py`.

## Run your event

1. Sign in from the sidebar and **Create new event**. Save its six-character code.
2. In **Question studio → Questions & teams**, choose **Number of teams** (2–10), name each team, add one question per line, then **Save questions and teams**. New events include three practice rounds; replace those questions before sharing the survey.
3. Host the app on an address everyone can reach. In **Audience & QR**, enter that public URL, download the QR, and share it before the game. Phones must be able to access that URL; `localhost` only works on your own computer.
4. People scan and submit short answers to all questions. Use **Refresh counts** for the current total. Export collected responses as a backup.
5. Close the survey. In **Question studio → Review & publish rankings**, group equivalent answers, such as `tv = television`. All variants should point directly to the final label: avoid chained mappings. Edit display labels and add other accepted guesses separated by semicolons. Grouping is manual so the host decides which meanings belong together.
6. Choose 3–6 answers and publish. The game uses response counts as points, sorts ties alphabetically, and closes collection. Republish only when you intend to reset game scores.
7. Open **Game board** on the host laptop. Open the **projector screen** link from Audience & QR on the display. It updates every second and receives only revealed answers.
8. **Enable sounds** on the host or projector with the speaker button. Enable only one to avoid doubling the sound. Browsers require a user click before audio can play. Fullscreen is available within the board.

The host checks typed guesses, or reveals a tile manually when a valid wording is not in the accepted guesses. Rank 1 has the biggest celebration; ranks 2 and 3 have distinct fanfares and confetti. Lower ranked hits have a short chime. Unranked answers get a buzzer and strike. Repeat answers do not add strikes or points.

**Bank points & continue is the only action that awards points.** Select the team, then bank its pending points while keeping the question open. This increases the selected team's score, clears pending points and turn strikes, and stops the timer; revealed answers stay visible. Select another team and start its timer to guess the remaining answers. For example, bank 34 for Team A and 23 for Team B separately; their scores become 34 and 23, and revealed answers cannot score again. Choose a 1×, 2×, or 3× multiplier before revealing.

**Finish round awards nothing.** It discards all unbanked points, clears strikes and the timer, loads the next question with a hidden board, and selects the next team in roster order (wrapping from the last team to the first). Points previously banked remain in the team totals. On the last question it clears unbanked points and finishes the game without advancing beyond the last question. There is no separate Next round button. Undo restores up to 20 previous actions, including banking or finishing a round; undoing a finish restores the previous question and its pending points. If an old version already awarded points you did not intend to award, undo that old award first. Keys inside the board: **1–6** reveal, **X** strike, **U** undo. Refresh the host page if another host has changed the event.

### One-minute answer timer

In **Game board**, select the guessing team and click **Start 60s** in the **60 seconds per answer** panel when you finish reading the question. The host and projector show the same countdown.

- Submit a guess with **Check answer** or **Enter** before the clock reaches zero. Typing without submitting does not stop the timer.
- While the timer is running, only a new correct answer (including a manual reveal) starts a fresh 60 seconds. Wrong guesses, manual strikes, and already revealed answers keep the original deadline. The third strike stops the clock at its remaining time.
- If time expires, the server adds **one strike**, plays the usual miss effect if sound is enabled, and stops at **0:00**. It will not keep adding strikes. Click **Start 60s** to begin another attempt.
- **Pause** freezes the remaining time. **Resume** continues it. **Reset** stops the clock and prepares a fresh minute; it does not add a strike.
- Changing teams, awarding points, starting the next round, or revealing all answers stops the clock. It also stops after the third strike. The host can start a fresh timer for a steal attempt after selecting another team.
- Undoing an action restores the game values and stops the timer at a fresh minute, preventing an expired timer from immediately adding the strike again.

The timer uses a saved server deadline, so refreshing the page does not give extra time. The host and projector check expiration every second while connected. If both are closed, the deadline is still retained and one timeout strike is applied when either view is opened again. Existing saved events gain the timer automatically; no database migration is needed.

With more than two teams, the host and projector show every team in a compact scoreboard. Select any team's card on the host board to give it control or award it the bank. You can add teams to an existing event; scores remain attached to their numbered slots. Reducing the count removes teams from the end, and teams with points cannot be removed. Names must be unique. Saving a roster change clears undo history so undo cannot restore an outdated roster. Strikes remain attached to the current round and are cleared for the next round; selecting another team does not clear them.

To update an existing Streamlit deployment, replace `app.py`, `game.py`, and the contents of `frontend/` in the deployed project, then redeploy. Existing events and surveys use the same database format; no database migration is required. Export responses before redeploying if you use the host's temporary local disk.

Include `.streamlit/config.toml` when deploying to keep the default dark theme. Native survey and setup controls follow Streamlit's selected theme, including a user-selected light theme. The game board has explicit dark surfaces and contrasting text; revealed answers and disabled controls retain readable text. If a browser still shows old colours after an update, refresh the page with Ctrl+F5 (Cmd+Shift+R on a Mac).

## CSV collection for 600 people

### Ready-made questions and answers — no poll

Use **Question studio → Import ready-made game**. Download `manual-questions-template.csv`, replace its rows with your own content, and save as CSV UTF-8. Use one row per answer:

```csv
question,answer,points,aliases
Name a party food.,Pizza,50,pizzas
Name a party food.,Biryani,30,
Name a party food.,Sandwiches,20,sandwich
```

Repeat exactly the same question text for all of its answers. `aliases` is optional and accepts alternate guesses separated by semicolons. Points are whole numbers from 0 to 999999 and do not need to total 100. Import up to 25 questions, each with 1–6 answers. Question order follows the first appearance in the file; answers rank by points, highest first, with CSV order breaking ties.

Upload the file, inspect the preview, tick **Replace current questions and reset scores**, then click **Import and start game**. Select **Game board** in the sidebar. This closes the survey, keeps your team names, resets scores and timers, and loads the board immediately. No audience survey or ranking publication step is required. Use a new event if the current event already contains audience responses. The board labels these as host-prepared answers rather than claiming a survey was conducted.

### Audience response CSV

You can collect responses in a separate form service and import its CSV. Use the downloadable template: **one respondent per row**, with columns `q1`, `q2`, etc. Rename the exported question headers to match the app's question IDs. Blank answers are excluded from that question's denominator; the import needs at least one question column. UTF-8 CSV, commas, quoted cells, and a BOM are supported. Answer length is capped at 120 characters and files at 20,000 respondents / 10 MB.

Importing the exact same file twice does nothing the second time. Modified or overlapping exports are separate batches, so import a single final export to avoid counting the same respondents twice. Native responses and imported responses are combined. Keep collection open while importing; close it before publishing.

## Streamlit hosting

Deploy this directory to your Streamlit host with entry point `app.py` and `requirements.txt`. Do not upload `.deps`, `data`, secrets, or screenshots. Configure secrets using the host's settings; see `.streamlit/secrets.example.toml`.

```toml
HOST_PASSWORD = "a-long-random-host-password"
SURVEY_SIGNING_KEY = "a-different-long-random-value"
PUBLIC_APP_URL = "https://your-app.streamlit.app"
DATABASE_URL = "postgresql+psycopg://user:password@host:5432/database?sslmode=require"
```

Keep the signing key stable through the collection period. PostgreSQL support is included but has **not been tested against a live database** in this build. SQLite is the default at `data/showdown.db`, with WAL, transactions, and a 30-second busy timeout. Use a persistent disk if keeping SQLite. A temporary hosting filesystem can lose event data on restart; use a durable database for the real event.

**Capacity:** a local database test saved 600 submissions with 32 concurrent workers in about 2.9 seconds. This is not a test of 600 browser sessions or your network and hosting plan. Streamlit keeps a WebSocket for each connected user, so rehearse the actual plan before the event. External form collection + CSV import keeps those audience connections off the game host. For replicas, configure sticky sessions and a shared database. [Streamlit architecture](https://docs.streamlit.io/develop/concepts/architecture/architecture).

The public survey collects no names or emails. A signed personal link prevents accidental resubmission after refreshing that link; it is **not one-person verification**. A person who opens a fresh generic QR link can submit again. Share only the generic QR link; don't share individual participant URLs. Host access uses a shared password over the app's HTTPS connection. Keep event codes private until sharing; projector links are public to anyone with the code.

## Project files and checks

- `app.py`: host login, survey, QR, CSV import, answer review, projector.
- `game.py`: scoring rules, normalization, aggregation, SQLite/PostgreSQL persistence and concurrent update checks.
- `frontend/`: custom Streamlit game board, synthesized audio, rank effects, keyboard controls, reduced-motion support. Google Fonts are optional; system fonts provide a fallback. No audio files or external sound downloads are needed.
- `tests/`: game rules, answer masking, CSV, duplicate prevention, concurrent storage, and Streamlit UI tests.

With a normal Python install: `python run_tests.py`.

With this PC's embedded Python:

```powershell
& '..\AI Proofing\VLM\LAMAR\python_embed\python.exe' run_tests.py
```

No public deployment has been made. The event host must supply the public app URL and hosting secrets before distributing the QR.
