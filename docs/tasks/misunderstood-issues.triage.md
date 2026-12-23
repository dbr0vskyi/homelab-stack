# Triage: misunderstood-issues

## Task

Stated in the run's prompt (no task file): a misunderstood or contradicted answer opens no issue for an ability the home has. Today a misunderstood question is filed under the ability it was probably about, so it can open or reopen a public issue "Missing ability: weather" although the home has that ability.

The task also says: leave `src/homespeaker/brain/`, `src/homespeaker/gateway/` and `src/homespeaker/telegram/bot.py` as they are; `src/homespeaker/telegram/watch.py` may change. Another change will soon touch `src/homespeaker/unanswered/instructions.md` and `unanswered/evaluation.py`, so keep the changes there small. Cases already kept stay readable. Tests never touch the network. Tests, examples and documents use made-up questions only.

## Acceptance criteria

1. A case whose cause is `misunderstood` never opens or reopens an issue for an ability. All such cases lead to one issue of their own, "Questions are misunderstood", which names only the ways in (speaker, Telegram), under the existing rules for one open issue, reopening and finding it by its fixed lines.
2. An answer that a tool result contradicts gets a cause of its own, `contradicted by a tool`, with one issue of its own in the same way, and never one for an ability; the check's instructions and the case file cover it, with at least 3 made-up cases, whose expected verdict names the cause.
3. The owner's daily message lists both kinds in words that say what happened, apart from missing abilities.
4. `homespeaker unanswered` still shows the probable ability in a case.
5. No text of a question, answer or explanation reaches GitHub, proven as today.
6. The operator measures the whole set with the real model, 3 times: no answered question is wrongly found, no refusal is missed, and the causes of the misunderstood and contradicted cases are right.

## Intent

- Goal: the public issues ask only for abilities the home lacks, and a home that hears a question wrongly or answers against its own tools shows up as that problem
- In scope: a new cause `contradicted by a tool`; one issue for misunderstood cases and one for contradicted cases; no ability issue from either; the owner's daily message about cases; the check's instructions; made-up check cases with an expected cause, and the evaluation reading and reporting it; the documents these make false (specs, `docs/setup-guide.md`, `evals/README.md`)
- Out of scope: closing or editing ability issues already opened from misunderstood cases; rewriting the cause of cases already kept; making the home understand or answer better; new abilities; any change to `brain/`, `gateway/` or `telegram/bot.py`; a change to how `homespeaker unanswered` groups cases; the morning message about failed questions (TGB-B9)
- Assumptions:
  - A1: a kept case that already has the cause `misunderstood` follows the new rule from the next run, so it leads to the new issue and reopens no ability issue. If wrong: the issue rules need a way to tell old cases from new ones
  - A2: a check still names a probable ability for both causes; only the issues and the daily message stop treating it as missing. If wrong: the verdict's shape and CASE-B12 change
  - A3: "all such cases" includes those whose probable ability is `other`, which today get no issue. If wrong: ISS-B5 stays as it is and such cases open nothing
  - A4: "names only the ways in" means the ways in of the cases found when the issue is opened, written once; the text of an existing issue is not edited. If wrong: the bot needs a request that edits an issue, and a behaviour for it
  - A5: "the owner's daily message" is the message about cases (ALR-B5), and the links of the two new issues are in it like those of other issues (ALR-B6). If wrong: another alert is changed, or the links are left out
  - A6: criterion 6 is the operator's measurement after the code is delivered; no test proves it. If wrong: the run cannot finish without a Claude API key

## Existing documents

- `docs/specs/ability-issues.spec.md`: the daily run, one issue per missing ability and per technical failure, reopening, the closed lists an issue is made of, the marker lines (ISS-B1 to ISS-B14)
- `docs/specs/question-cases.spec.md`: the closed list of causes (CASE-B11) and of abilities (CASE-B12), what a case holds (CASE-B10), a check that names an unknown cause (CASE-B13)
- `docs/specs/case-check.spec.md`: what the model is told; a tool result that contradicts an answer leaves it not answered (CASE-B8, CHK-B13), a misheard question is `misunderstood` (CHK-B10, CHK-B12); no rule for the cause of a contradicted answer
- `docs/specs/case-check-evaluation.spec.md`: the check cases and the report of misses, wrongly found cases and wrong abilities; no expected cause
- `docs/specs/owner-alerts.spec.md`: the message about cases counts by missing ability and by stage and kind (ALR-B5), links issues (ALR-B6), explains `other` (ALR-B7)
- `docs/specs/case-store.spec.md`: `homespeaker unanswered` groups by missing ability (STORE-B6) and shows a group in full (STORE-B7)
- `docs/setup-guide.md`: its part on unanswered questions says the bot opens an issue for each missing ability
- `evals/README.md`: the format of a check case; `expect` holds `answered` and `ability` only

## Uncertainties

- U1 terms: when a tool result contradicts an answer because the answer is about another thing than the one asked (a departure board of another stop), is the cause `misunderstood`, as the instructions say today, or `contradicted by a tool`? Shapes which of the two issues such a case leads to and what the check is told. Route: owner
- U2 limits: does one case open each of the two new issues and one later case reopen it, as for an ability, or are three within 7 days needed, as for a technical failure? Shapes the opening and reopening behaviours. Route: owner
- U3 scope: does the daily message still give the check's explanation of a misunderstood or contradicted case whose probable ability is `other`? Shapes ALR-B7. Route: owner
- U4 names: what are the fixed marker lines of the two issues, and the title of the one for contradicted answers? Detail, the task fixes only the title "Questions are misunderstood"; an issue is found by its lines, not its title. Route: plan
- U5 names: in which words does the daily message name the two kinds? Detail, criterion 3 asks that they say what happened. Route: plan
- U6 data: how does a check case name its expected cause, and must it for every case that is not answered or only for the misunderstood and contradicted ones? Detail, the existing misheard cases need the cause for criterion 6 to be measured, and `evaluation.py` is to change little. Route: plan
- U7 life cycle: a program not yet updated that shares the data folder cannot read a case with the new cause; what order of update is needed? Detail, cases already kept stay readable either way. Route: plan

## Gaps

- G1 spec update: the closed list of causes has no `contradicted by a tool`, a cause a check finds. `docs/specs/question-cases.spec.md` owns the list (CASE-B11, CASE-B13). Searched `docs/specs/` for "contradict": no cause of that name. Findable
- G2 existing behaviour: the cause of a contradicted answer is `could not help`, or `misunderstood` where it is about another thing (`src/homespeaker/unanswered/instructions.md`, part "Cause"); no spec states it, and the task changes it. Owner `docs/specs/case-check.spec.md`. Searched `docs/specs/` for "contradict": CASE-B8 and CHK-B13 say when it is not answered, not with which cause. Findable
- G3 spec update: a case that is `misunderstood` or contradicted opens and reopens no ability issue. `docs/specs/ability-issues.spec.md` opens and reopens one for every case of a named ability (ISS-B2, ISS-B4). Findable
- G4 spec gap: one issue for all cases of each of these two causes, `other` included, opened, kept single, reopened and found again by its fixed lines. Owner `docs/specs/ability-issues.spec.md`, whose Purpose and ISS-B3, ISS-B5, ISS-B9, ISS-B10, ISS-B11 and ISS-B14 speak of abilities and technical failures only. Searched `docs/specs/` for "misunderstood", "contradict": nothing about issues. Findable
- G5 spec update: these two issues name only the ways in, a closed list that ISS-B8 does not give an issue. `docs/specs/ability-issues.spec.md` states what an issue holds. Findable
- G6 existing behaviour: an issue's title and text are written when it is opened and are not edited later, so its `Causes:` line is that of the first run (`src/homespeaker/unanswered/issues.py`, `run`). Owner `docs/specs/ability-issues.spec.md`. Searched it for "edit", "update", "Causes": no behaviour states it. Findable
- G7 spec update: the message about cases lists the two kinds apart from missing abilities, in words that say what happened. `docs/specs/owner-alerts.spec.md` counts every case with an ability under that missing ability (ALR-B5, ALR-B7) and links the issues of ISS-B2, B4, B6 and B7 only (ALR-B6). Findable
- G8 spec update: the check cases hold at least 3 contradicted answers, a case names its expected cause and the report lists a wrong cause. `docs/specs/case-check-evaluation.spec.md` knows abilities only (CEV-B1, CEV-B2, CEV-B4). Findable
- G9 spec update: `homespeaker unanswered` shows the probable ability in a case. `docs/specs/case-store.spec.md` states it. Covered by STORE-B6 and STORE-AC6
- G10 spec update: no word of a question, answer or explanation reaches GitHub. `docs/specs/ability-issues.spec.md` states it. Covered by ISS-B8 and ISS-AC7

## Owner decisions

- U1: An answer is about another thing than the one asked, and a tool result shows it (for example, departures of another stop). Which cause should it get?
  - Options: a) `misunderstood`, so `contradicted by a tool` is only for a wrong claim about what was asked; b) `contradicted by a tool`, whenever a tool result shows the answer wrong
  - Default: a
  - If wrong: such cases are counted in the other of the two issues, and the check's instructions, their spec and the expected causes of some check cases change
- U2: How many cases should open, or reopen, the issue for misunderstood questions and the one for contradicted answers?
  - Options: a) one case opens it and one later case reopens it, as for a missing ability; b) three cases within 7 days, as for a technical failure
  - Default: a
  - If wrong: a single slip of the hearing or of the model makes a public issue, or reopens a closed one, until the rule is changed
- U3: The daily message gives the check's explanation of each case whose ability is `other`. Should it also give it for a misunderstood or contradicted case whose probable ability is `other`?
  - Options: a) no, those cases are only counted under their own kind; b) yes, under their own kind
  - Default: a
  - If wrong: the owner reads with `homespeaker unanswered` why such a case was kept, until the message gains the line

## Route

- Deliver: code
- Route: discovery
