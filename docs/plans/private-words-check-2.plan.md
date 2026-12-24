---
task: private-words-check-2
complexity: complex
status: in-progress
specs: [docs/specs/personal-details.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: keep personal details out of the public repository

## 0. Hand-off

- Triage note: `docs/tasks/private-words-check-2.triage.md`; discovery hand-off: `docs/tasks/private-words-check-2.handoff.md`
- Specs read: `docs/specs/personal-details.spec.md`, `docs/specs/dev-checks.spec.md`, `docs/specs/settings.spec.md`; decision `docs/adr/private-word-list-outside-every-clone.adr.md`; research `docs/research/commit-and-push-hooks.rsrch.md`, `docs/research/commit-addresses.rsrch.md`
- Opened beyond the reading list: `tempergraph.commands.json` (allowed commands); `tests/conftest.py`, `tests/test_stack.py`, `tests/test_trace_store.py` and searches of `tests/` (fixtures, and tests that read tracked files or the documents to change); `src/homespeaker/__init__.py` (cost of an import); `docs/adr/scan-for-secrets-with-gitleaks.adr.md` (stays true); searches of tracked files for values of the four shapes.
- Complexity: more than 3 phases, more than 12 rows and more than 10 files.
- Why this design: one small standard-library package does all four checks, so words, shapes and output rules live in one place. The commit and push checks are git hooks of the repository's own (`commit-msg`, which `git commit` and `git merge` both run with the message written, and `pre-push`): pre-commit's push stage sees one ref only, and its hooks come from the checked-out branch, so an older branch would go unchecked.

### Code and commands (R1 to R9, R11)

- Package `src/homespeaker/personal_details/`: `words.py` (the list and matching), `shapes.py` (the shapes and allowed values), `changes.py` (what git says was added), `command.py` (the git command that runs the commit hook), `report.py` (findings and output), `__main__.py` (the modes). It sits in `src/`, so ruff, strict mypy and pytest cover it (`tests/test_dev_checks.py` pins mypy to `src` and `tests`). It imports the standard library only, and itself by relative imports, so that it starts fast and also runs as a copy.
- `PRIVATE_WORDS_FILE` is not a field of `Settings`: only this check reads it, from the environment, never from `.env`. `settings.spec.md` does not change, and `CLAUDE.md` says so.
- `python -m homespeaker.personal_details` takes `commit <message file>`, `push <remote> <url>` (git's lines on standard input), `range <base> <head>` or `text [file]`. Exit 0: nothing found; 1: a finding; 2: the check could not run.
- git and `ps` are run without a shell, as `evaluation/scores.py` runs git, with their output captured and never passed on.

### Hooks (R6 to R8, R13)

- One tracked script, `scripts/personal-details-hook.sh`, with a marker comment, is installed as both `commit-msg` and `pre-push`; its own name picks the mode `commit` or `push`, and it passes git's arguments and standard input on. In a work tree that has `src/homespeaker/personal_details` it runs `uv run python -m homespeaker.personal_details`. In one that has not (a branch older than this change; worktrees share hooks) it runs the copy of the package beside the hooks: `PYTHONPATH=<hooks folder> uv run --no-project --python 3.14 python -P -m personal_details`. So each commit and push is checked whatever branch it is made from.
- `scripts/install-hooks.sh`, run by `make hooks`, runs `uv run pre-commit install` (the hooks of `.pre-commit-config.yaml`, which does not change) and copies the script and the package folder into `git rev-parse --git-path hooks`. It refuses to replace a `commit-msg` or `pre-push` hook without the marker. A second run refreshes the copies; an existing clone runs it once (U13). `pre-commit run --all-files` does not run this check.

### The committing command (R6)

- The commit mode needs two options that git gives a hook no sign of: `--amend` and `--cleanup`. `command.py` walks up from its parent process (`ps -ww -o ppid= -o comm= -p <pid>`) to the nearest one whose program is `git`, and reads its arguments (`ps -ww -o command= -p <pid>`). A subcommand that is a git alias (`git config --get alias.<name>`) is expanded. A unique abbreviation of either option counts; reading stops at `--`. A word of a message that looks like `--amend` counts too, which only widens what is checked.
- No `git` among the parents (the mode run by hand): a plain commit with no option. A `ps` that fails is a check that could not run.

### What is checked (R4, R6 to R9, R11)

- git plumbing only (`diff-index --cached`, `diff-tree -r`, with `--raw --patch -z -M --unified=0`), so a user's diff settings change nothing. Paths come from the raw entries, never from patch headers; a type change has two patch parts. A binary file gives its name only. Names are added paths and the new paths of renames. A first commit is compared with the empty tree. Moved and copied lines count as added.
- Text is decoded as UTF-8, a byte that is none being replaced, so the rest is still searched.
- Phrase over a line break (U8): a file's added lines with consecutive numbers are searched as one text. An unchanged line is not joined to them, and a comment sign between the parts is no separator (PERS-B4).
- Merge (PERS-B12): diff against each parent; keep the added lines, by path and new line number, and the added names that every diff has. At commit the parents are `HEAD` and those in `MERGE_HEAD`; where git has not written it yet (a merge without conflicts), they are the ids in the `GITHEAD_<id>` variables that `git merge` sets. A test with a real `git merge` proves this.
- Amend (`--amend` on the committing command, so also the reword of a rebase): the parents of the commit being made are those of `HEAD`, not `HEAD`. So everything the new commit adds to them counts, what the replaced commit added included, however it was made (cherry-pick, `--no-verify`, before a word was listed). An amended root commit is compared with the empty tree, an amended merge by the merge rule.
- Commit message: with `GIT_EDITOR` equal to `:` (no editor), the whole file. Else the cleanup mode is the command's `--cleanup`, or `commit.cleanup`, or `default`. From git's scissors line on is cut when the mode is `scissors` or a `diff --git` line follows it (`-v`). Comment lines (`core.commentString` or `core.commentChar`, default `#`) are dropped only in the modes `default` and `strip`.
- Addresses: from `git var GIT_AUTHOR_IDENT` and `GIT_COMMITTER_IDENT`; at push from each new commit. Only the email shape applies to them (DEV-B14, DEV-B16); listed words are not searched in names or addresses.
- Push: git's ref lines are read from standard input before anything else runs. A deletion is skipped, so a published name can be removed. Every pushed `refs/heads/` name is checked, with new commits or without. Commits pushed by a tag are checked, the tag's name and message are not (A4).
- What the remote has is asked of the remote at each push, never of tracking refs, which may be stale: `git ls-remote <url>` lists its tips, and those the clone lacks are fetched as objects only, changing no ref (`git fetch --stdin --no-tags --no-write-fetch-head --refmap= <url>`). New commits are `rev-list <pushed commits> --not <the tips that name a commit>`. An empty remote makes all history new (DEV-B16). Either command failing is a check that could not run.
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
- A `~` in `PRIVATE_WORDS_FILE` is expanded and a relative path starts at the current folder (U10). PERS-B19 covers every work tree of the clone (`git worktree list`, then `git check-ignore` in the one that holds the list, without the hook's `GIT_DIR`, `GIT_WORK_TREE` and `GIT_INDEX_FILE`). Outside a repository there is no such refusal and no allow file.
- `make text-check` takes one file: `@uv run python -m homespeaker.personal_details text "$$FILE"`, so no name is echoed or read as shell code; an empty `FILE` means standard input.

### Tests

- Real git in temporary repositories and local remotes, with every `GIT_*` variable removed, `HOME` moved and `PRIVATE_WORDS_FILE` unset unless the test sets it, so the developer's repository and list are never read. Hooks are installed by `scripts/install-hooks.sh`, with `PRE_COMMIT_ALLOW_NO_CONFIG=1` (the temporary repository has no hook configuration), `uv` pointed at this project without a sync, and `UV_PYTHON_INSTALL_DIR` kept at the developer's with downloads off.
- Cases that need their own test: an amend of a cherry-picked commit that holds a listed word (plain, with `--reset-author` and through an alias); an amend whose replaced commit's parent holds the word, which is made; `--cleanup=verbatim` with an editor; a push after the branch holding a commit was deleted on the remote; a push to a remote that is ahead of the clone; a commit and a push from a work tree without the package.
- Every value of a shape that a tracked file needs is built at run time from parts. No commit of this run writes one out, not even for a while, because CI reads each commit (DEV-B19).
- DEV-B20 (U14): stage 1,000 added lines with a list of 200 entries, time the hook's command three times and take the fastest, as `tests/test_trams_speed.py` does.

### Left lines that need no row

- Other hooks print file names: PERS-B14 binds the output of this check only.
- Author and committer names against the list, and addresses in CI: the hand-off's open questions take their default, not checked.
- The committer address of GitHub's website: not confirmed by any source, so no line allows it.
- A further unusable entry (U11): PERS-B18 rejects only an entry with no letter or digit.
- `--no-verify` and a clone without hooks leave CI's shape check only (A2).
- By hand, after the merge: the owner runs `make hooks` and writes the list. No file under `.claude/` changes.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 8, AC 9, AC 10 | The word list is one file in the home folder or the one the variable names, one entry per line. Without a list one line says that only shapes were checked. A missing named file, an unreadable list, an unusable entry or a list in the clone that git does not ignore stops the check | PERS-B1, PERS-B2, PERS-B15 to PERS-B19, PERS-AC1, PERS-AC2, PERS-AC15 to PERS-AC19 |
| R2 | AC 4 | A listed word or phrase is found whatever its case, diacritics and separators, and inside a longer word only with `*` | PERS-B3 to PERS-B5, PERS-AC3 to PERS-AC5 |
| R3 | AC 6 | With or without a list, the commit, push and text checks report the four personal shapes | PERS-B6 to PERS-B9, PERS-AC6 to PERS-AC9 |
| R4 | AC 11 | A line of `.allowed-shapes` allows one value of a shape everywhere, and never a listed word | PERS-B10, PERS-B11, PERS-AC10, PERS-AC11 |
| R5 | AC 5 | Every report names the kind and the place, and no output on any path repeats what was found or the text around it | PERS-B13, PERS-B14, PERS-AC13, PERS-AC14 |
| R6 | AC 1 | `git commit` and `git merge` are refused for a detail in an added line, an added or new name or the message of the commit they make, an amended one included; a merge adds only what no parent holds | DEV-B13, PERS-B12, DEV-AC13, PERS-AC12 |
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

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_personal_details.py` | PERS-AC1, PERS-AC2, AC 8 | New file, with fake words, `HOME` moved to a temporary folder and each shape value built from parts. The variable unset or empty reads the file in the home folder, a set one reads the named file only, `~` is expanded and a relative path starts at the current folder; an entry with a comment, an entry with `#` inside a word, a comment line and a blank line give two entries | ✓ 2026-12-24 |
| 1.2 | test | R1 | `tests/test_personal_details.py` | PERS-AC15, PERS-AC16, AC 9 | No list and a list of no entry give the one line that says only shapes were checked and where the list belongs, and shapes are still found; a variable that names a missing file fails, naming the variable and not the path | ✓ 2026-12-24 |
| 1.3 | test | R1 | `tests/test_personal_details.py` | PERS-AC17, PERS-AC18, PERS-AC19, AC 10 | A list with no read right and a list whose third line is not UTF-8 fail, the second naming line 3; a line of punctuation only fails with its number and without the line, and `*a7` is used; in a temporary repository a list that git does not ignore is refused, also from another work tree of the clone, and an ignored one is read | ✓ 2026-12-24 |
| 1.4 | test | R2 | `tests/test_personal_details.py` | PERS-AC3, PERS-AC4, PERS-AC5, AC 4 | Case and diacritics either way, the letters that NFKD does not split included; a two-word entry across a space, tab, hyphen, underscore and line break and not across a comma; not inside a longer word unless the entry starts with `*`, and found between underscores; each finding has the line number | ✓ 2026-12-24 |
| 1.5 | test | R3 | `tests/test_personal_details.py` | PERS-AC6, PERS-AC7, PERS-AC8, PERS-AC9, AC 6 | Each of the four shapes with no list, on both sides of each rule of section 0: allowed domains and the one allowed address against another domain and a subdomain; a host name written out against names in angle brackets, the listed stand-in names and the bare ending; six pairs with each separator against five, a mixed separator and a longer run; a home path of an unknown user against each listed user, `~` and `/home/` alone | ✓ 2026-12-24 |
| 1.6 | test | R4 | `tests/test_personal_details.py` | PERS-AC10, PERS-AC11, AC 11 | A line of the allow file, read as the list is, removes exactly that value of each shape (case included) and no other value of the shape; a listed word inside an allowed address, or written as an allow line, is still reported | ✓ 2026-12-24 |
| 1.7 | test | R5, R7 | `tests/test_personal_details.py` | PERS-AC13, PERS-AC14, AC 5 | The report of a finding names the kind and each place of section 0 (file and line, commit message and line, added file name, pushed branch number, author's and committer's address, text line, with the short commit id where there is one); no report holds the word, the value or the line; a path with a finding is replaced by its number among the changed files; a refused address brings the advice with `git config user.email` and `users.noreply.github.com` | ✓ 2026-12-24 |
| 1.8 | code | R1, R2, R3, R4, R5 | `src/homespeaker/personal_details/__init__.py` | | New package with a docstring that says what it checks and that it imports the standard library only, and itself by relative imports | ✓ 2026-12-24 |
| 1.9 | code | R1, R2 | `src/homespeaker/personal_details/words.py` | | Find the list (variable or home file), read its lines and comments, refuse a missing named file, an unreadable or non-UTF-8 list, an unusable entry and a list in the clone that git does not ignore, without printing an entry or a path; fold text line by line and match each entry's pattern, as section 0 says | ✓ 2026-12-24 |
| 1.10 | code | R3, R4 | `src/homespeaker/personal_details/shapes.py` | | Find the four shapes with their lines, with the allowed domains, address, stand-in names and users of section 0, and drop a value that exactly matches an entry of the allow text given by the caller, read with the list's line rule | ✓ 2026-12-24 |
| 1.11 | code | R1, R5, R7 | `src/homespeaker/personal_details/report.py` | | Findings with kind and place, the path shown only when nothing is found in it, the line that says only shapes were checked, the address advice, the fixed sentence and exception type of an unexpected error, and the output rules of section 0 | ✓ 2026-12-24 |

### Phase 2: The commit check and the text command

Goal: `make hooks` installs a `commit-msg` hook that refuses a `git commit`, an amend or a `git merge` with a detail or a refused address, in under 2 seconds, and `make text-check` refuses a text (R5 to R7, R9, R10, R13); proved with real git in `tests/test_personal_hooks.py`.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R6, R13 | `tests/test_personal_hooks.py` | DEV-AC13, AC 1, AC 14 | New file with the temporary repositories, hook installation and environment of section 0 (Tests). `git commit` is refused for a listed word in an added line, a phrase over two added lines, an added name, a renamed file's new name and the message, and is made for a word only in a removed line or only in a binary file's bytes; a type change, a first commit and a commit from a work tree without the package are checked. Installing refuses a `commit-msg` hook without the marker and a second run refreshes the copies | ✓ 2026-12-24 |
| 2.2 | test | R6 | `tests/test_personal_hooks.py` | DEV-AC13, AC 1 | The message and amend cases: comment lines and the `-v` diff are not read, `--cleanup=verbatim` with an editor reads comment lines; an amend of a cherry-picked commit with a listed word is refused (plain, with `--reset-author` and through an alias); an amend whose replaced commit's parent holds the word is made; an amended root commit is checked | ✓ 2026-12-24 |
| 2.3 | test | R6 | `tests/test_personal_hooks.py` | PERS-AC12, AC 1 | A real `git merge` without conflicts and one whose conflict is resolved by hand: a detail a parent holds (line or name) is not reported, and one the resolution writes is refused | ✓ 2026-12-24 |
| 2.4 | test | R4, R5 | `tests/test_personal_hooks.py` | PERS-AC10, PERS-AC13, PERS-AC14, AC 5, AC 11 | At commit an allowed value of the staged `.allowed-shapes` passes in a file, a file name, the message and the address; refusals name kind and place and hold no word, value, line or unclean file name; a check that cannot run (a failing git call, an unexpected error on a line with a listed word, a wrong argument) exits 2 with none of them and no traceback | ✓ 2026-12-24 |
| 2.5 | test | R7 | `tests/test_personal_hooks.py` | DEV-AC14, DEV-AC15, AC 7 | `git commit` and `git merge` are refused for a reported author's address (`--author` included) and committer's address, the output naming `git config user.email` and `users.noreply.github.com` and not the address; an address at that domain passes | ✓ 2026-12-24 |
| 2.6 | test | R9 | `tests/test_personal_hooks.py` | DEV-AC18, AC 3 | `make text-check` exits non-zero for a listed word and for a shape value, from `FILE` and from standard input, and 0 for a text with neither; the file's name is not echoed, and one with shell signs is read as a name | ✓ 2026-12-24 |
| 2.7 | test | R10 | `tests/test_personal_hooks.py` | DEV-AC20, AC 15 | 1,000 staged added lines and a list of 200 entries: the installed hook's command, timed three times, takes under 2 seconds at its fastest | ✓ 2026-12-24 |
| 2.8 | code | R6, R7 | `src/homespeaker/personal_details/changes.py` | | Read from git, without a shell and with captured output, the added lines and names of the commit being made (index against its parents, with the merge and amend rules and `GITHEAD_` variables), the cleaned commit message and the author's and committer's addresses, as section 0 (What is checked) says | ✓ 2026-12-24 |
| 2.9 | code | R6 | `src/homespeaker/personal_details/command.py` | | Find the `git` command that runs the hook among the parent processes with `ps`, expand an alias, and read `--amend` and `--cleanup` with their abbreviations; no git parent means no option, a failing `ps` means the check could not run | ✓ 2026-12-24 |
| 2.10 | code | R5, R6, R7, R9 | `src/homespeaker/personal_details/__main__.py` | | The modes `commit <message file>` and `text [file]` with exit 0, 1 and 2: load the list, the staged or work-tree `.allowed-shapes`, search lines, joined consecutive lines, names, message and addresses, print the report, and replace the argument parser's message and every traceback | ✓ 2026-12-24 |
| 2.11 | code | R6, R13 | `scripts/personal-details-hook.sh` | | New hook script with the marker comment: its own name picks the mode `commit` or `push`, it passes arguments and standard input on, and it runs the package of the work tree or else the copy beside the hooks, with the two commands of section 0 (Hooks) | ✓ 2026-12-24 |
| 2.12 | code | R13 | `scripts/install-hooks.sh` | | New script: run `uv run pre-commit install`, then copy the hook script as `commit-msg`, executable, and the package folder into `git rev-parse --git-path hooks`; refuse to replace a hook without the marker; a second run refreshes the copies | ✓ 2026-12-24 |
| 2.13 | code | R9, R13 | `Makefile` | | Add the targets `hooks` (runs `bash scripts/install-hooks.sh`) and `text-check` (the recipe of section 0, `FILE` passed as `"$$FILE"`, empty meaning standard input), both in `.PHONY` and outside `check` | ✓ 2026-12-24 |

### Phase 3: Push and CI

Goal: `make hooks` installs the `pre-push` hook too, a push that would publish a detail is refused (proved in `tests/test_personal_hooks.py`), and CI fails such a pull request for shapes, with `.allowed-shapes` holding Dependabot's address, `support` at `github.com` (proved in `tests/test_dev_checks.py`) (R7, R8, R11, R13).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R8, R13 | `tests/test_personal_hooks.py` | DEV-AC16, AC 2, AC 14 | With a local bare remote and the installed `pre-push` hook: a push is refused for a word one new commit adds and a following one removes (also in a name or message), and for a second branch's cherry-picked commit; it passes for a commit the remote has; a push from a work tree without the package is checked; installing refuses a `pre-push` hook without the marker | ✓ 2026-12-24 |
| 3.2 | test | R8 | `tests/test_personal_hooks.py` | DEV-AC16, AC 2 | The remote's state: a push after the branch holding a commit was deleted on the remote, a push to a remote ahead of the clone (no ref of the clone changes), an empty remote where all history is new, a deletion that is let through, a tag's commits checked, and a remote that cannot be listed ends with exit 2 and none of git's output | ✓ 2026-12-24 |
| 3.3 | test | R5, R8 | `tests/test_personal_hooks.py` | DEV-AC17, PERS-AC13, PERS-AC14, AC 2, AC 5 | A new branch name with a listed word or a shape is refused with new commits and without them, a local name pushed under a clean one passes, and the output names the kind, the branch's place and the commit and never the name | ✓ 2026-12-24 |
| 3.4 | test | R4, R7, R8 | `tests/test_personal_hooks.py` | DEV-AC16, DEV-AC15, PERS-AC10, AC 7, AC 11 | A new commit with a reported author's or committer's address is refused at push with the advice of `git config user.email`; a value allowed by `.allowed-shapes` in the pushed tips passes in lines, names, messages, addresses and the branch name | ✓ 2026-12-24 |
| 3.5 | test | R11 | `tests/test_dev_checks.py` | DEV-AC19, AC 12 | The `check` job has a pull-request-only step after `uv sync` that runs `range` with `BASE_REF` and `HEAD_SHA` from `env`; run with no list in a temporary repository, `range` fails for a shape in an added line, a file name or a message, also one removed by a following commit, and passes for commits that add none, a base commit that holds one and a commit with a listed word only | ✓ 2026-12-24 |
| 3.6 | test | R11 | `tests/test_dev_checks.py` | DEV-AC22, AC 12 | The tracked `.allowed-shapes` holds `support` at `github.com` (built from parts), and `range` passes a commit whose message holds Dependabot's sign-off with it | ✓ 2026-12-24 |
| 3.7 | code | R8, R11 | `src/homespeaker/personal_details/changes.py` | | Read git's push lines, ask the remote for its tips with `ls-remote`, fetch the missing objects without changing a ref, list the new commits, and give each commit's added lines, names, message and addresses (diffed against its parents, a root against the empty tree); give the commits of `base..head` for `range` | ✓ 2026-12-24 |
| 3.8 | code | R7, R8, R11 | `src/homespeaker/personal_details/__main__.py` | | Add the modes `push <remote> <url>` (standard input read first, deletions skipped, every `refs/heads/` name checked, allow file from the pushed tips) and `range <base> <head>` (lines, names and messages only, allow file from the head commit) | ✓ 2026-12-24 |
| 3.9 | code | R8, R13 | `scripts/install-hooks.sh` | | Install the same hook script as `pre-push` too, with the same refusal of a hook without the marker | ✓ 2026-12-24 |
| 3.10 | code | R11 | `.github/workflows/ci.yml` | | Add to the `check` job the pull-request-only step of section 0 (What is checked, CI), with `BASE_REF` and `HEAD_SHA` in `env` | ✓ 2026-12-24 |
| 3.11 | code | R4, R11 | `.allowed-shapes` | | New file with a comment that says what a line does, and the line with Dependabot's sign-off address, `support` at `github.com`, with its reason | ✓ 2026-12-24 |

### Phase 4: Tracked files and documents

Goal: every tracked file passes the shape check, each made-up address it needs (those at subdomains of `example.org` and at a `.test` domain in `tests/test_brain_web_addresses.py` among them) being a reviewed line of `.allowed-shapes`, and the setup guide, `CLAUDE.md` and `README.md` say how to use the check (R12 to R14); proved in `tests/test_dev_checks.py`. A reported value that is not made up or a tool's is removed, never allowed.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R12 | `tests/test_dev_checks.py` | DEV-AC21, AC 13 | Every file of `git ls-files` is checked as a text, and its path too, with no list and the tracked `.allowed-shapes`; nothing is reported, and a failure names the file and line only | ✓ 2026-12-24 |
| 4.2 | test | R13 | `tests/test_dev_checks.py` | DEV-AC23, AC 14 | The setup guide holds `make hooks`, also for an existing clone, the default list path, `PRIVATE_WORDS_FILE`, the one-entry-per-line form with `#` comments and `*`, and the rule to check the text of a pull request, an issue or a comment with `make text-check` before posting it | ✓ 2026-12-24 |
| 4.3 | test | R13 | `tests/test_dev_checks.py` | DEV-AC24, AC 14 | `CLAUDE.md` names `make text-check` in a rule that says such texts are checked with it before they are posted | ✓ 2026-12-24 |
| 4.4 | test | R14 | `tests/test_dev_checks.py` | DEV-AC1, AC 16 | The checks of `make check` cover the new code: both new scripts exist under `scripts/`, `bash scripts/check-shell-syntax.sh` exits 0 on the tracked folders, and `make -n check` runs it, ruff, mypy and pytest | ✓ 2026-12-24 |
| 4.5 | code | R4, R12, R14 | `.allowed-shapes` | | Add one reviewed line with its reason for each made-up address that row 4.1 reports: the three at subdomains of `example.org` and the one at a `.test` domain in `tests/test_brain_web_addresses.py`; a reported value that is not made up or a tool's is removed from its file instead | ✓ 2026-12-24 |
| 4.6 | docs | R13 | `docs/setup-guide.md` | | Under "The Python project", replace the `pre-commit install` line with `make hooks` and add a part on personal details: what commit, push and CI check, running `make hooks` once in an existing clone, the word list's path, variable and form, `.allowed-shapes`, and checking the text of a pull request, an issue or a comment with `make text-check` (`FILE` or standard input) before posting it | ✓ 2026-12-24 |
| 4.7 | docs | R13 | `CLAUDE.md` | | Add `make hooks` and `make text-check` to Commands; add the rule that the text of a pull request, an issue or a comment is checked with `make text-check` before it is posted; say in the settings rule that `PRIVATE_WORDS_FILE` is not a setting and is read from the environment by the check only | ✓ 2026-12-24 |
| 4.8 | docs | R11, R13 | `README.md` | | Replace the `pre-commit install` line of the quick start and its comment with `make hooks`; add the shape check of a pull request's commits to what CI runs; say in "Public repository, private life" that the hooks and CI refuse personal details, with a link to the setup guide | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest tests/test_personal_details.py`
- `uv run pytest tests/test_personal_hooks.py`
- `uv run pytest tests/test_dev_checks.py`
- `uv run pytest`
- `make check`

`uv run pytest` and `make check` run every test, those that carry a `DEV-` or `SYS-` id or read `README.md`, the setup guide, the hook configuration or the CI workflow included.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_personal_hooks.py` | `uv run pytest tests/test_personal_hooks.py` |
| AC 2 | `tests/test_personal_hooks.py` | `uv run pytest tests/test_personal_hooks.py` |
| AC 3 | `tests/test_personal_hooks.py` | `uv run pytest tests/test_personal_hooks.py` |
| AC 4 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 5 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 6 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 7 | `tests/test_personal_hooks.py` | `uv run pytest tests/test_personal_hooks.py` |
| AC 8 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 9 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 10 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 11 | `tests/test_personal_details.py` | `uv run pytest tests/test_personal_details.py` |
| AC 12 | `tests/test_dev_checks.py` | `uv run pytest tests/test_dev_checks.py` |
| AC 13 | `tests/test_dev_checks.py` | `uv run pytest tests/test_dev_checks.py` |
| AC 14 | `tests/test_dev_checks.py` | `uv run pytest tests/test_dev_checks.py` |
| AC 15 | `tests/test_personal_hooks.py` | `uv run pytest tests/test_personal_hooks.py` |
| AC 16 | `tests/test_dev_checks.py` | `make check` |

## 4. Docs to update

- `docs/setup-guide.md`: its install command sets up no commit-message or push hook, and it says nothing of the word list or `make text-check` (DEV-B22)
- `CLAUDE.md`: it names no `make text-check`, no `make hooks` and no rule for texts, and its settings rule has to say that `PRIVATE_WORDS_FILE` is not a setting (DEV-B23)
- `README.md`: its install command and that command's comment are out of date, and its list of what CI runs lacks the shape check
