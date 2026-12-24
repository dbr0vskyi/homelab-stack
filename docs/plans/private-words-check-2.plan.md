---
task: private-words-check-2
complexity: complex
status: planned
specs: [docs/specs/personal-details.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: keep personal details out of the public repository

## 0. Hand-off

- Triage note: `docs/tasks/private-words-check-2.triage.md`; discovery hand-off: `docs/tasks/private-words-check-2.handoff.md`
- Specs read: `docs/specs/personal-details.spec.md`, `docs/specs/dev-checks.spec.md`, `docs/specs/settings.spec.md`; decision `docs/adr/private-word-list-outside-every-clone.adr.md`; research `docs/research/commit-and-push-hooks.rsrch.md`, `docs/research/commit-addresses.rsrch.md`
- Opened beyond the reading list: `tempergraph.commands.json` (allowed commands); `tests/conftest.py`, `tests/test_stack.py`, `tests/test_trace_store.py` and searches of `tests/` (fixtures, and tests that read tracked files or the documents to change); `src/homespeaker/__init__.py` (cost of an import); `docs/adr/scan-for-secrets-with-gitleaks.adr.md` (stays true); searches of tracked files for values of the four shapes.
- Complexity: more than 3 phases, more than 12 rows and more than 10 files.
- Why this design: one small standard-library package does all four checks, so words, shapes and output rules live in one place. The commit check is one pre-commit hook at the `commit-msg` stage, which `git commit` and `git merge` both run, after `--author` is applied and with the message written. The push check is a git hook of its own, because pre-commit's push stage sees one ref only.

### Code and commands (R1 to R9, R11)

- Package `src/homespeaker/personal_details/`: `words.py` (the list and matching), `shapes.py` (the shapes and allowed values), `changes.py` (what git says was added), `report.py` (findings and output), `__main__.py` (the modes). It sits in `src/`, so ruff, strict mypy and pytest cover it (`tests/test_dev_checks.py` pins mypy to `src` and `tests`). It imports the standard library only, so that it starts fast.
- `PRIVATE_WORDS_FILE` is not a field of `Settings`: only this check reads it, from the environment, never from `.env`. `settings.spec.md` does not change, and `CLAUDE.md` says so.
- `python -m homespeaker.personal_details` takes `commit <message file>`, `push <remote> <url>` (git's lines on standard input), `range <base> <head>` or `text [file]`. Exit 0: nothing found; 1: a finding; 2: the check could not run.
- git is run without a shell, as `evaluation/scores.py` does, with its output captured and never passed on.

### Hooks (R6 to R8, R13)

- Commit: one local hook `personal-details` in `.pre-commit-config.yaml`: `stages: [commit-msg]`, `always_run: true`, `verbose: true`, `language: system`, entry `uv run python -m homespeaker.personal_details commit`. It checks added lines, names, message, author and committer in one run. The file also gets `default_install_hook_types: [pre-commit, commit-msg]` and `default_stages: [pre-commit]`, so the existing hooks, gitleaks among them (DEV-B4), run where they ran before.
- Push: the tracked `scripts/pre-push-hook.sh` carries a marker comment, goes to the top of the work tree and runs `push "$@"` with git's standard input. In a work tree with no `src/homespeaker/personal_details` folder (an older branch, since worktrees share hooks) it refuses and says to merge `main`, or to push with `--no-verify` after checking by hand.
- `scripts/install-hooks.sh`, run by `make hooks`, runs `uv run pre-commit install` and copies that script to `pre-push` in `git rev-parse --git-path hooks`. It refuses to replace a `pre-push` hook without the marker. An existing clone runs it once more (U13). `pre-commit run --all-files` does not run this check.

### What is checked (R4, R6 to R9, R11)

- git plumbing only (`diff-index --cached`, `diff-tree -r`, with `--raw --patch -z -M --unified=0`), so a user's diff settings change nothing. Paths come from the raw entries, never from patch headers; a type change has two patch parts. A binary file gives its name only. Names are added paths and the new paths of renames. A first commit is compared with the empty tree. Moved and copied lines count as added.
- Text is decoded as UTF-8, a byte that is none being replaced, so the rest is still searched.
- Phrase over a line break (U8): a file's added lines with consecutive numbers are searched as one text. An unchanged line is not joined to them, and a comment sign between the parts is no separator (PERS-B4).
- Merge (PERS-B12): diff against each parent; keep the added lines, by path and new line number, and the added names that every diff has. At commit the parents are `HEAD` and those in `MERGE_HEAD`; where git has not written it yet (a merge without conflicts), they are the ids in the `GITHEAD_<id>` variables that `git merge` sets. A test with a real `git merge` proves this.
- Amend: at commit, the added lines are the staged change against `HEAD`. What the amended commit held was checked when it was made, and the push reads the whole commit.
- Commit message: with `GIT_EDITOR` equal to `:` (no editor), the whole file. Else cut from git's scissors line on, and drop comment lines (`core.commentString` or `core.commentChar`, default `#`) unless `commit.cleanup` is `verbatim`, `whitespace` or `scissors`.
- Addresses: from `git var GIT_AUTHOR_IDENT` and `GIT_COMMITTER_IDENT`; at push from each new commit. Only the email shape applies to them (DEV-B14, DEV-B16); listed words are not searched in names or addresses.
- Push: a deletion is skipped, so a published name can be removed. Every pushed `refs/heads/` name is checked, with new commits or without. Commits pushed by a tag are checked, the tag's name and message are not (A4). New commits are `rev-list` of the pushed commits without the remote's ids from standard input that exist here and without `--remotes=<remote>`. When there is no tracking ref for that remote (a URL, never fetched), the tips of `git ls-remote <url>` that exist here are left out too. An empty remote makes all history new (DEV-B16).
- CI: a step of the `check` job, pull requests only, runs `uv run --locked python -m homespeaker.personal_details range "origin/$BASE_REF" "$HEAD_SHA"`, both passed through `env`, `HEAD_SHA` being `github.event.pull_request.head.sha`, so GitHub's merge commit is not read. It checks lines, names and messages of `base..head`: no address, no branch name.
- `.allowed-shapes` is read from what is checked: the index at commit, the pushed commits' tips together at push, the head commit in `range`, the work tree for a text. A value matches exactly, case included: the address, the whole host name, the six pairs, or `/Users/` or `/home/` with the user name.

### Matching and shapes (R2 to R4)

- Folding (U9): NFKD, casefold, drop combining marks, then map `ł đ ð ø ħ ŧ ı æ œ þ` to plain letters. Each line is folded on its own and the newlines kept, so a match's line is the count of newlines before it. `folding.py` knows Polish letters only, and `stops.fold` removes line breaks.
- An entry's pattern: after one leading `*`, split the folded entry at spaces, tabs, hyphens and underscores, escape the parts and join them by one or more of those or line breaks. Without `*`, a first or last character that is a letter or digit must not touch another letter or digit.
- Email: a local part of letters, digits and `._%+-`, `@`, and a domain with a dot whose last label is letters or `xn--`. Allowed: the domain is one of the four exactly, in any case (a subdomain is not "at" that domain, PERS-B6), or the whole address is `noreply@anthropic.com`. An SSH remote of this form is reported too, and a line may allow it. An address without a dot in its domain is none.
- Tailscale: one or more names, each in angle brackets or of letters, digits, `-` and `_`, then `.ts.net`. Reported when any name is neither in brackets nor one of `example`, `your-machine`, `your-tailnet`, `pi-name`, `tailnet-name`.
- Hardware address: exactly six pairs with the same separator. A longer run, such as a fingerprint, is not one (PERS-B8).
- Home folder: `/Users/` or `/home/` not preceded by a letter, digit, `.`, `_`, `~` or `-`, then a user name of letters, digits, `.`, `_` and `-` that ends in a letter or digit. Made-up and container users, not reported: `pi`, `gateway`, `nonroot`, `user`, `username`, `you`, `alice`, `bob`.

### Output and the list (R1, R5, R9)

- Places: the file and line; the commit message and line; the name of an added file; the name of a pushed branch (its number among the pushed refs); the author's or committer's address; the line of the given text. At push and in `range` the short commit id comes first where there is a commit.
- A path is printed only when the check finds nothing in it; else "a file whose name is not shown (changed file N of M)" (U2). A branch name with a finding is never printed.
- The variable parts of the output are clean paths, commit ids and numbers. The check's own wording is public and says nothing about the list. Never printed: a found value, a line, the expanded list path, the text file's name, git's error output, an exception's message or a traceback. An unexpected error prints a fixed sentence and the exception's type and exits 2. The argument parser's own error message is replaced too.
- A `~` in `PRIVATE_WORDS_FILE` is expanded and a relative path starts at the current folder (U10). PERS-B19 covers every work tree of the clone (`git worktree list`, then `git check-ignore` in the one that holds the list). Outside a repository there is no such refusal and no allow file.
- `make text-check` takes one file: `@uv run python -m homespeaker.personal_details text "$$FILE"`, so no name is echoed or read as shell code; an empty `FILE` means standard input.

### Tests

- Real git in temporary repositories, with every `GIT_*` variable removed, `HOME` moved and `PRIVATE_WORDS_FILE` unset unless the test sets it, so the developer's repository and list are never read. Hooks are installed from the real configuration cut down to the local hook of this check (the other repositories would need the network), with `uv` pointed at this project without a sync, and `PRE_COMMIT_HOME` in a temporary folder.
- Every value of a shape that a tracked file needs is built at run time from parts. No commit of this run writes one out, not even for a while, because CI reads each commit (DEV-B19).
- DEV-B20 (U14): stage 1,000 added lines with a list of 200 entries, time the hook's command three times and take the fastest, as `tests/test_trams_speed.py` does.

### Left lines that need no row

- Other hooks print file names: PERS-B14 binds the output of this check only.
- Author and committer names against the list, and addresses in CI: the hand-off's open questions take their default, not checked.
- The committer address of GitHub's website: not confirmed by any source, so no line allows it.
- A further unusable entry (U11): PERS-B18 rejects only an entry with no letter or digit.
- `--no-verify`, `SKIP` and a clone without hooks leave CI's shape check only (A2).
- By hand, after the merge: the owner runs `make hooks` and writes the list. No file under `.claude/` changes.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 8, AC 9, AC 10 | The word list is one file in the home folder or the one the variable names, one entry per line. Without a list one line says that only shapes were checked. A missing named file, an unreadable list, an unusable entry or a list in the clone that git does not ignore stops the check | PERS-B1, PERS-B2, PERS-B15 to PERS-B19, PERS-AC1, PERS-AC2, PERS-AC15 to PERS-AC19 |
| R2 | AC 4 | A listed word or phrase is found whatever its case, diacritics and separators, and inside a longer word only with `*` | PERS-B3 to PERS-B5, PERS-AC3 to PERS-AC5 |
| R3 | AC 6 | With or without a list, the commit, push and text checks report the four personal shapes | PERS-B6 to PERS-B9, PERS-AC6 to PERS-AC9 |
| R4 | AC 11 | A line of `.allowed-shapes` allows one value of a shape everywhere, and never a listed word | PERS-B10, PERS-B11, PERS-AC10, PERS-AC11 |
| R5 | AC 5 | Every report names the kind and the place, and no output on any path repeats what was found or the text around it | PERS-B13, PERS-B14, PERS-AC13, PERS-AC14 |
| R6 | AC 1 | `git commit` and `git merge` are refused for a detail in an added line, an added or new name or the message; a merge adds only what no parent holds | DEV-B13, PERS-B12, DEV-AC13, PERS-AC12 |
| R7 | AC 7 | A commit under a refused author or committer address is refused, and the refusal, at commit and at push, says how to set GitHub's private address | DEV-B14, DEV-B15, DEV-AC14, DEV-AC15 |
| R8 | AC 2, AC 7 | A push is refused for a detail or a refused address in a commit the remote lacks, and for a detail in a pushed branch name | DEV-B16, DEV-B17, DEV-AC16, DEV-AC17 |
| R9 | AC 3 | `make text-check` checks a file or standard input and exits non-zero on a detail | DEV-B18, DEV-AC18 |
| R10 | AC 15 | The check of a commit takes under 2 seconds | DEV-B20, DEV-AC20 |
| R11 | AC 12 | CI fails a pull request whose commits hold a shape, with no list, and Dependabot's sign-off is allowed | DEV-B19, DEV-AC19, DEV-AC22 |
| R12 | AC 13 | The tracked files hold no shape value beyond the allowed ones | DEV-B21, DEV-AC21 |
| R13 | AC 14 | The hooks for commits and pushes install with one command, and the setup guide and `CLAUDE.md` say how to install them, write the list and check texts | DEV-B22, DEV-B23, DEV-AC23, DEV-AC24 |
| R14 | AC 16 | `make check` passes | DEV-B1, DEV-AC1 |

## 2. Phases

### Phase 1: Finding a detail in a text

Goal: given a text, the word list and the allowed values, the package reports every listed word and every shape with its line and repeats none of them, and refuses a list it cannot use (R1 to R5); proved in `tests/test_personal_details.py`.
Weight: heavy (many-tests)

### Phase 2: The commit check and the text command

Goal: the installed `commit-msg` hook refuses a `git commit` or `git merge` with a detail or a refused address, in under 2 seconds, and `make text-check` refuses a text (R5 to R7, R9, R10); proved with real git in `tests/test_personal_hooks.py`.
Weight: heavy (many-tests)

### Phase 3: Push and CI

Goal: `make hooks` installs both hooks, a push that would publish a detail is refused (proved in `tests/test_personal_hooks.py`), and CI fails such a pull request for shapes, with `.allowed-shapes` holding Dependabot's address, `support` at `github.com` (proved in `tests/test_dev_checks.py`) (R7, R8, R11, R13).
Weight: heavy (many-tests)

### Phase 4: Tracked files and documents

Goal: every tracked file passes the shape check, each made-up address it needs (those at subdomains of `example.org` and at a `.test` domain in `tests/test_brain_web_addresses.py` among them) being a reviewed line of `.allowed-shapes`, and the setup guide, `CLAUDE.md` and `README.md` say how to use the check (R12 to R14); proved in `tests/test_dev_checks.py`. A reported value that is not made up or a tool's is removed, never allowed.
Weight: light

## 3. Verification

- `uv run pytest tests/test_personal_details.py`
- `uv run pytest tests/test_personal_hooks.py`
- `uv run pytest tests/test_dev_checks.py`
- `uv run pytest`
- `make check`

`uv run pytest` and `make check` run every test, those that carry a `DEV-` or `SYS-` id or read `README.md`, the setup guide, the hook configuration or the CI workflow included.

## 4. Docs to update

- `docs/setup-guide.md`: its install command sets up no commit-message or push hook, and it says nothing of the word list or `make text-check` (DEV-B22)
- `CLAUDE.md`: it names no `make text-check`, no `make hooks` and no rule for texts, and its settings rule has to say that `PRIVATE_WORDS_FILE` is not a setting (DEV-B23)
- `README.md`: its install command and that command's comment are out of date, and its list of what CI runs lacks the shape check
