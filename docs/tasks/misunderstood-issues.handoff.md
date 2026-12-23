# Hand-off: misunderstood-issues

## Problem

A question the home misunderstood is filed under the ability it was probably about, so it can open or reopen "Missing ability: weather" although the home has that ability. Misunderstood questions and answers that a tool result contradicts must lead to one issue per cause and to no ability issue, and be told apart from missing abilities.

## Gaps closed

- G1: `docs/specs/question-cases.spec.md` (CASE-B11, Purpose): `contradicted by a tool` is a cause that a check finds
- G2: `docs/specs/case-check.spec.md` (CHK-B14, CHK-B15): a contradicted claim about what was asked is `contradicted by a tool`; an answer about another thing stays `misunderstood`
- G3: `docs/specs/ability-issues.spec.md` (ISS-B15, ISS-B2, ISS-B4, ISS-B5)
- G4: `docs/specs/ability-issues.spec.md` (Purpose, ISS-B2, ISS-B3, ISS-B4, ISS-B9, ISS-B10, ISS-B11, ISS-B14, ISS-B17): each case has one subject, and each of the two causes is a subject like a missing ability
- G5: `docs/specs/ability-issues.spec.md` (ISS-B8, ISS-B16)
- G6: `docs/specs/ability-issues.spec.md` (ISS-B18, ISS-B19)
- G7: `docs/specs/owner-alerts.spec.md` (ALR-B5, ALR-B7)
- G8: `docs/specs/case-check-evaluation.spec.md` (Purpose, CEV-B11, CEV-B12, CEV-B13)
- G9: no edit. STORE-B6 and STORE-AC6 (`docs/specs/case-store.spec.md`) group a case under its ability whatever its cause, and STORE-B7 shows all it holds (`src/homespeaker/unanswered/cases.py` lines 151-154, `src/homespeaker/unanswered/text.py` lines 12-33)
- G10: `docs/specs/ability-issues.spec.md` (ISS-B8, ISS-AC7) covers it. ISS-B8 was edited for G5 only; its bar on words of a question, answer or explanation is unchanged

## Uncertainties closed

- U1: Assumed: a, an answer about another thing than the one asked is `misunderstood`, also where a tool result shows it, and `contradicted by a tool` is for a wrong claim about what was asked. If wrong: such cases are counted in the other of the two issues, and CHK-B14, CHK-B15, the instructions and the expected causes of some check cases change
- U2: Assumed: a, one case opens either issue and one later case reopens it, as for a missing ability. If wrong: a single slip of the hearing or of the model makes a public issue, or reopens a closed one, until ISS-B2 and ISS-B4 change
- U3: Assumed: a, the message gives no explanation of a misunderstood or contradicted case whose ability is `other`. If wrong: the owner reads why with `homespeaker unanswered` until ALR-B7 changes

## Changed documents

- `docs/specs/ability-issues.spec.md`: Purpose, one row each under Depends on and Does not own; ISS-B2 to ISS-B5, ISS-B8 to ISS-B11 and ISS-B14 edited; new ISS-B15 to ISS-B19; ISS-AC2, AC4, AC9, AC13 edited; new ISS-AC15 to AC22
- `docs/specs/question-cases.spec.md`: Purpose and CASE-B11
- `docs/specs/case-check.spec.md`: new CHK-B14, CHK-B15, CHK-AC14, CHK-AC15
- `docs/specs/case-check-evaluation.spec.md`: Purpose, one row under Depends on; new CEV-B11 to CEV-B13 and CEV-AC11 to AC13
- `docs/specs/owner-alerts.spec.md`: one row under Depends on; ALR-B5, ALR-B7, ALR-AC8 and ALR-AC10 edited

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a

## Inferred behaviours

- ISS-B18: read and tested. `src/homespeaker/unanswered/issues.py` (lines 90-94, 136-163); `tests/test_unanswered_issues.py` (lines 187-198, no request for an open issue; line 488, a reopening sends the state alone)
- ISS-B19: read in `src/homespeaker/unanswered/issues.py` (lines 138-140); `tests/test_unanswered_issues.py` (line 485) asserts the cause's words in the opened text
- CHK-B15: read in `src/homespeaker/unanswered/instructions.md` (lines 70-71), sent whole as the system prompt (`src/homespeaker/unanswered/check.py` line 84); kept by the default of U1

## Open questions

- None

## Left to the plan

- U4: the marker line of each cause issue and the title of the one for contradicted answers. The line must differ from every line an ability issue can hold, also one opened earlier: its text may hold `Causes: misunderstood` (`src/homespeaker/unanswered/issues.py` line 140), and `_find` takes any issue whose text holds every marker line, an open one first (lines 166-177). If a marker matched that line, no cause issue would be opened (ISS-AC22)
- U5: the words of the daily message for the two kinds (ALR-B5) and where their lines stand
- U6: how a check case names its expected cause. CEV-B11 and CEV-B12 require it for the contradicted and the misunderstanding cases; whether other not-answered cases name one is open. CEV-B13 lists a case with a wrong ability and a wrong cause in both lists, so today's `elif` chain (`src/homespeaker/unanswered/evaluation.py` lines 152-159) does not do
- U7: a program not yet updated skips a case with the new cause (`src/homespeaker/unanswered/store.py` lines 159-164): it does not list, tell or file it, and deletes it only after the kept days, by the file's age (lines 133-140). Say in what order, or that together, the bot, the gateway and the brain are updated
- A refusal, a half answer or a question back that a tool result contradicts also fits `could not help`: CHK-B14 makes it `contradicted by a tool` where the contradicted words are about what was asked, so the instructions should leave the model one choice
- The contradicted check cases also expect an ability, and a wrong one fails the run (`src/homespeaker/unanswered/evaluation.py` lines 113-115). The list has none for a tram question about the right stop and line, so prefer questions whose ability is plain, such as weather or a reminder
- `misheard-stop-unknown` is answered "I couldn't find a stop called ...", which the real model may call `could not help`; CEV-B12 expects `misunderstood`. `ask-back-named-stop` and `ask-back-settled-before` are no misunderstandings
- The opening line "The home could not answer a question." (`src/homespeaker/unanswered/issues.py` line 34) reads oddly for an answer that was wrong; the cause issues may use other fixed words
- Upgrade: the first run opens the cause issue from the `misunderstood` cases already kept. Ability issues opened earlier from such cases stay as they are, `Causes:` line included, and no such case reopens them
- Going back to an older program files kept `misunderstood` cases under abilities again; the cause issues stay on GitHub and it does not know them
- A cause issue names the ways in found when it is opened only; a later way in does not show (ISS-B18)

## Reach

- `src/homespeaker/unanswered/cases.py` (lines 17-32, 151-161): `Cause` gains a value; `CHECK_CAUSES` repeats the check's causes and nothing in `src/` or `tests/` uses it; `Case.group` ignores the cause
- `src/homespeaker/unanswered/check.py` (lines 28-44): the `Literal` of the causes a check may give is the schema sent to the model and validates the reply
- `src/homespeaker/unanswered/issues.py` (lines 34, 116-196): `run` groups by `case.ability` whatever the cause, and writes title, text and marker
- `src/homespeaker/unanswered/notes.py` (lines 246-267): keeps the verdict's cause and ability and writes the cause in the question's log line; no change seen
- `src/homespeaker/unanswered/text.py` (lines 12-21) and `src/homespeaker/cli.py` (lines 344-348): group by `Case.group`, which `homespeaker unanswered` must keep (STORE-B6), so the message cannot be changed by changing that property
- `src/homespeaker/unanswered/store.py` (lines 127-164): reads cases and skips one it cannot validate
- `tests/test_unanswered_eval.py` (lines 62-69, 201-221): the fake verdict always says `could not help`, so the run over the whole case file must give each case its cause
- `tests/test_unanswered_notes.py` (lines 338-369, 408-442): pins words of the instructions, "its cause is `misunderstood`" among them, and the three check causes

## Reading list

- `docs/specs/ability-issues.spec.md` (Purpose, ISS-B2 to B5, B8, B14 to B19): the subjects, the markers and what each issue holds
- `docs/specs/owner-alerts.spec.md` (ALR-B5, B6, B7): what the daily message counts and explains
- `docs/specs/case-check.spec.md` (CHK-B10, B13, B14, B15): what the instructions must say about causes
- `docs/specs/case-check-evaluation.spec.md` (CEV-B4, B11 to B13): the new check cases and the wrong-cause list
- `docs/specs/question-cases.spec.md` (CASE-B11): the closed list of causes
- `src/homespeaker/unanswered/cases.py` (lines 10-51, 133-161): the enums and the case
- `src/homespeaker/unanswered/check.py` (lines 28-44): where the new cause must be accepted
- `src/homespeaker/unanswered/instructions.md` (lines 23-75): the cause list and the contradiction sentence; keep the change small
- `src/homespeaker/unanswered/issues.py` (lines 34, 116-196): the grouping, the texts and the marker match
- `src/homespeaker/telegram/watch.py` (lines 165-192, 224-238): the daily run and `case_message`
- `src/homespeaker/unanswered/evaluation.py` (lines 45-160): `Expected`, `Report` and the comparison; keep the change small
- `evals/case-checks.yaml` (lines 208-258, 455-474): the misheard cases that need a cause, beside which the contradicted ones go
- `evals/README.md` (lines 88-116): the fields, kinds, report lists and exit codes, false after the change
- `docs/setup-guide.md` (line 194): says an issue is opened for each missing ability only
- `tests/test_unanswered_issues.py` (lines 146-198, 464-488): the case helper and the proof that no words reach GitHub
- `tests/test_telegram_watch.py` (lines 346-449): helpers and exact message texts
- `tests/test_unanswered_eval.py` (lines 37-69, 201-254): the set of kinds, the fake verdict and the report test
- `tests/test_unanswered_notes.py` (lines 323-442): tests of the instructions and of each check cause
