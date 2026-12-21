GATE: OPEN — 32 design findings remain. No waivers were added.

# Validation

Thirty functional tests pass (latest full run: 10.1 seconds). JavaScript syntax checks and Python compilation pass. The local Streamlit health endpoint returned 200 in the initial build.

Bank-and-finish update: Bank points & continue is the only score-crediting action. Finish round discards pending points, resets the turn, loads the next question, and selects the next team, leaving banked scores unchanged. The final question ends the game without advancing. Legacy award and next action names also finish without awarding points, protecting against old cached clients. Tests cover discarded points, banked totals, turn/timer reset, undo across question changes, ten-team rotation, final-question handling, and old action names. The frontend has one Finish round button and no separate Next round button.

Correct-answer-only timer reset: wrong guesses and manual strikes preserve the current deadline, timer ID, and paused remaining time. A new correct answer or manual reveal refreshes the minute; repeats do not. The third strike stops at the actual remaining time. Regression checks cover a wrong guess at 59 seconds followed by timeout at 60 seconds, manual strikes, paused timers, repeats, and correct-answer resets.

Question limit update: manual entry and ready-made CSV import now share a 25-question limit, with up to 6 answers each. Boundary checks accept a complete 150-answer file (25 × 6), preserve question IDs through q25, and reject a 26th question. Existing events require no database migration.

Direct ranked-CSV import update: Question studio now provides an Import ready-made game tab, downloadable template, preview, and an explicit replacement/reset checkbox. Tests cover question and answer order, descending points, tie order, accepted guesses, invalid headers/scores/blank answers, duplicate or ambiguous guesses, limits, score/timer resets, persistence with a closed survey, and transaction-level protection for events with collected responses. The native studio UI was loaded with Streamlit AppTest; the uploader's file-selection interaction was not exercised in a browser. The existing open marketing-page design findings are unchanged.

One-minute timer update (2026-12-21): added saved server deadlines, start/pause/resume/reset controls, automatic next-attempt timing, one-strike expiration, and host/projector polling. Tests exercise a full 60-second deadline using a controlled clock, late guesses, duplicate expiry, concurrent polling, pause/resume, reset, repeated answers, stale actions, legacy events, team changes, awards, final answers, and undo. A separate real Streamlit projector test used an isolated event with a shortened deadline; the database recorded exactly one timeout strike at version 2, and another tick did not change the version. Browser screenshots at 1440 and 390 also checked the clock and timer controls. A real-DOM fixture verified that repeated server-style renders do not replace a typed answer or lose its caret, including when paused. The full marketing-page gate remains open as previously reported.

Text-visibility update: removed forced dark backgrounds from native Streamlit pages so a light theme cannot put dark text on a hard-coded dark surface. The board declares its own dark colour scheme, explicit heading/input/answer colours, readable placeholders, and opaque disabled-control text. Native primary buttons use white on dark orange in both themes. Asset version tags refresh cached board CSS and JavaScript after deployment.

The browser contrast checker reports PASS for `contrast`, `text-contrast`, and `button-contrast` at 1440 and 390 pixels on a ten-team board with three revealed answers and disabled multiplier/reveal buttons. Its 21 unrelated marketing/layout findings in this targeted run were not treated as a full design pass. Native survey screenshots were inspected using an explicitly configured light theme at 1440 and the dark theme at 390 pixels; both show contrasting question labels, headings, captions, and submit text. Checks use local isolated servers, not the user's hosted deployment.

The multi-team update adds tests for configuring ten teams in the host studio, preserving scores on existing events, awarding the bank to team ten, undoing that award, rejecting invalid team selections, validating roster size and duplicate names, and guarding scored-team removal. The original two-team state format remains supported with no database schema migration. The original design-checker findings below remain open; the full marketing-page gate was not reset for this feature update.

Ten-team host and projector screenshots were inspected at 1440 pixels; the compact projector fits within 1440×900. The ten-team host layout was also inspected at 390 pixels, with all ten teams visible in a two-column grid and host controls below the board. These checks use the real frontend in standalone preview mode; the saved ten-team roster was verified separately through Streamlit AppTest.

The latest database-only burst test wrote 600 submissions using 32 workers in 3.33 seconds. This does not validate 600 WebSocket sessions, mobile devices, the venue network, or a hosting plan. PostgreSQL configuration is supported but was not exercised against a live service.

AppTest exercised password login, host routing, survey submission, closed surveys, and publishing real rankings. Core tests cover repeat guesses, aliases, misses, multipliers, scoring, steals via team selection, undo, hidden-answer masking, CSV normalization, tie ordering, duplicate submissions/imports, closed collection, question locking, and concurrent host update rejection.

Screenshots were inspected at 1440, 1024, and 390 pixels, including the running Streamlit app at 1440. The five-width standalone layout command crashed with a result-parsing error; therefore 820/768 inspection was not completed. The gate subsequently completed its own checks at 1440/390. Audio is synthesized in the browser and requires a click to enable; audible playback, physical QR scanning, the projector on a real display, and a full browser-to-browser show rehearsal remain to be checked. No public deployment was performed.

# Design checker interpretation

This is a live control surface with an answer board and simultaneous host controls. The website checker expects promotional heroes, full-screen scrolling sections, a call to action, a marketing heading hierarchy, and its own container markup. Those findings are recorded below rather than claiming the game meets that unrelated page structure. Scores and the current question are intentionally prominent. The detected button-text contrast issue was fixed with dark text on orange; phone multiplier targets were enlarged to 44 pixels and inactive strikes made more legible. No skill or checker files were changed.

Palette: the first deal, graphite-safety-orange; Sora/Figtree with system fallbacks. Voice: direct game-host instructions. No photography or client assets were used. Survey Showdown, Team Ember, Team Tide, the starter questions, and the practice response counts are editable rehearsal content. The public app URL, host password, optional signing key, durable database, and real questions are host configuration slots described in README.md.

Performance and full accessibility audits were not completed. Native Streamlit survey controls and visible focus states are present; reduced motion disables visual celebrations. Browser-generated effects, speech-reader announcements, and fullscreen permissions should be included in the event rehearsal.

# Remaining design findings

| Check | Widths | Finding |
| --- | --- | --- |
| hero-fill | 1440, 390 | the next section shows on the first screen: it starts at 174px on a 900px screen (the hero ends at 156px) |
| flush | 1440, 390 | its first line sits 0px under the top edge of section.stage, where the ground changes |
| flush | 1440, 390 | its first line sits 0px under the top edge of aside.controls, where the ground changes |
| cta | 1440, 390 | the hero has no button (the nav's does not count) |
| heading-scale | 1440, 390 | an h2 at 33.1px, as large as the h1 (26px) or larger |
| heading-scale | 1440, 390 | the figure "0" is set at 36px, larger than the h1 (26px) |
| run-on | 1440 | "Host controls / HOST": the heading runs its first sentence into the grey second one with no stop |
| moment-none | 1440 | a gaming page (--type) deals no moment: every kind carries one, two on a long page (moments.md) |
| hero-screen | 1440 | the hero ends at 81px on a 900px screen, 819px above the fold: it ends at the fold, 1px either way (SR-1) |
| hero-screen | 1440 | 801px of the next section shows on the first screen (from 99px on a 900px screen): nothing below the hero shows at load (SR-1) |
| section-height | 1440 | the section is 30px tall (0 screens), 870px short of one screen (900px): every section after the hero is one screen or two, 2px either way (SR-2) |
| section-air | 1440 | 18px of air between the content of these two sections: 128-480px (64-600px WARN) (SR-3) |
| one-section | 1440 | the screen at scroll 0px (stride 0) shows 61px of section 1 and the heading of section 2 whole and the content of 3 sections, over 24px each beside section 3: a screen shows one section (another may peek 8px, 24px WARN) (SR-4) |
| one-section | 1440 | a <header> sits directly in <main>: every part of <main> is a <section> (SR-4) |
| one-heading | 1440 | the section holds 3 h2 headings: one per section, first in its .wrap (SR-5) |
| one-heading | 1440 | headings of two sections show whole on one screen at 2 of 2 scroll positions (100%; at scroll 0, 50px), here with "Let the guessing begin.": at most 3% on a desktop (SR-5) |
| container-edges | 1440 | the content of section 1 runs 30px from the left and 30px from the right (read from its outermost blocks: no .wrap): the margin is 64-120px at 1440px (one container, equal margins, 2px either way) (SR-6) |
| container-edges | 1440 | the content of section 2 runs 30px from the left and 30px from the right (read from its outermost blocks: no .wrap): the margin is 64-120px at 1440px (one container, equal margins, 2px either way) (and 2 more like it: "Guessing nowTeam Ember0R", "Made for a room full of ") (SR-6) |
| container-edges | 1440 | a <a> at the top of the page, outside header.nav, main, footer.closing and nav.actionbar (SR-6) |
| container-edges | 1440 | a <div> at the top of the page, outside header.nav, main, footer.closing and nav.actionbar (and 5 more like it: canvas#confetti, "surveyshowdownRehearsal ", "Let the guessing begin.F") (SR-6) |
| container-edges | 1440 | 1 text block starts on a left line at x 1152, 1122px from the container's left: text starts on the container's left, or on one split line (x 615, 732, 849) (SR-6) |
| container-edges | 1440 | the h2 starts 1108px right of the container's left: every h1 and h2 starts on it, 2px either way (and 6 more like it: "Settle the round", x 465, x 366) (SR-6) |
| container-edges | 1440 | "Practice answers · replace with " is set centred across 1008px, over half the 1380px container: text that wide is set left (and 1 more like it: "Name something people do") (SR-6) |
| container-edges | 1440 | a box over half the container wide runs 30-1096px, not on the container's lines at 30-1410px (SR-6) |
| no-visual | 390 | no picture, effect or mock in this section; a feature section needs a visual |
| off-grid | 390 | left edge at 12px, 19px off the page margin at 31px (9 elements, like div.boardmeta) |
| off-grid | 390 | left edge at 50px, 19px off the page margin at 31px (9 elements, like div.boardmeta) |
| off-grid | 390 | left edge at 12px, 19px off the page margin at 31px (9 elements, like p) |
| off-grid | 390 | left edge at 12px, 19px off the page margin at 31px (9 elements, like div.boardmeta); 1 more in this section off the grid too (span:nth-of-type(1) at 12px) |
| off-grid | 390 | left edge at 12px, 19px off the page margin at 31px (9 elements, like div.boardmeta); 1 more in this section off the grid too (p at 12px) |
| off-grid | 390 | left edge at 44px, 13px off the page margin at 31px (9 elements, like p) |
| container | 1440, 390 | no .wrap |

# Retained warnings

The following checker warnings remain visible in the report; they are not silently waived. Most describe marketing conventions; the form status output exists outside the form, and sharing metadata is owned by the outer Streamlit app. Inspect these during any later accessibility or design audit.

- **copy-buttons**: "1" does not start with a verb (book, buy, try, start, get, see...) (and 8 more like it: "2", "3", "4", "5", ...)
- **copy-actions**: 11 different button labels on the page (at most 10)
- **section-gaps**: the sections overlap by 621px
- **one-screen**: 1 section is shorter than the screen, so the next one's heading or picture shows with it: "Name something people do first when they" is 715px of the 900px under the nav, and "Host controls HOST" shows below it
- **share-meta**: the head lacks og:title, og:description, og:image, twitter:card, an icon: a shared link shows no picture or title of its own
- **form-fields**: the form has no status line (role="status"): sending, sent and errors are never read out
- **button-styles**: on the phone 11 buttons run the full width of their column, but  "Skip to question" is 140px of 390px: one action in two sizes
- **off-grid**: the section's heading starts at 58px, 27px off the page margin (31px), and no other section starts there
- **heading-align**: 2 section headings sit on the left, 1 centred: "Name something people do"
- **copy-stat-strip**: stat strip x2
