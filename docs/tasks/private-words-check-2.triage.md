# Triage: private-words-check-2

## Task

Source: `docs/tasks/private-words-check.task.md`. Add a check that keeps personal details out of the public repository before each commit and push, in CI, and by a command for texts that do not go through git. The task's criteria are marked as written by Claude, not by the owner. It asks for `dev-checks.spec.md` to be changed first and for a decision record on where the private list lives and why.

## Acceptance criteria

1. With the hooks installed, a commit whose added lines, added or renamed file names or message hold a word of the private list is refused.
2. A push is refused when a commit that the remote does not have yet holds such a word in its added lines, file names or message, also when a later commit of the same push removes it, and also when the word is in the name of the pushed branch.
3. A command checks a text from a file or from standard input the same way, and exits non-zero when it holds such a word, so that the text of a pull request, an issue or a comment can be checked before it is posted.
4. A word is found regardless of upper and lower case and of diacritics, and a phrase also when its words are joined by spaces, hyphens, underscores or a line break. A word that is only a part of a longer word is not found, unless its entry in the list asks for that.
5. No output of the check, on any path including a failure of the check itself, holds a word of the list or the text around a finding. It says the kind of finding and where it is: the file and line, the commit's message or the branch name. A file or branch name that holds the word is not printed.
6. Without any list, the same three checks refuse these shapes: an email address outside `example.com`, `example.org`, `example.net`, `users.noreply.github.com` and `noreply@anthropic.com`; a host name of a Tailscale network other than a placeholder; a hardware (MAC) address; and a home folder path with a user name under `/Users` or `/home`, except the made-up and container users that the check names.
7. A commit is refused when its author's or committer's email address is one that criterion 6 refuses, and a push is refused when a new commit has such an address. The message says how to set GitHub's private address.
8. The list is one entry per line, with `#` comments and blank lines. Its default place is in the user's home folder, outside every clone, and an environment variable can name another file. When the list lies inside the repository and git does not ignore it, the check refuses to run and says why.
9. When there is no list, or it is empty, the check says in one line that only shapes were checked, says where the list belongs, and still passes a clean commit, so that somebody else can contribute.
10. A list that exists but cannot be read, or an entry that cannot be used, makes the check fail and names the line number, never the entry.
11. A false alarm on a shape can be allowed by a reviewed line in the repository. A word of the private list cannot be allowed there.
12. CI checks the shapes of criterion 6 in the added lines, file names and messages of the commits that a pull request brings, without any list, and fails the run on a finding.
13. The files that `main` tracks today pass the shape check, or each exception is allowed as in criterion 11.
14. The setup documentation says how to install the hooks for both commits and pushes, how to write the list, and that texts for pull requests and issues are checked with the command first. `CLAUDE.md` names the command and that rule.
15. The check of a normal commit takes less than two seconds on a laptop, apart from the start of pre-commit.
16. `make check` passes.

## Intent

- Goal: personal details of the household do not reach the public repository or its pull requests and issues, where they cannot be called back, and the check itself does not leak them into logs.
- In scope: a check of private words and of personal shapes at commit, at push and by a command; a shape check in CI; author and committer addresses; a list outside the repository; allowances for shapes; the spec change, a decision record, setup documentation and `CLAUDE.md`.
- Out of scope: cleaning or rewriting older commits; checking the whole history; posting or intercepting pull request, issue or comment text automatically; checking what the running programs write (for example the issues the Telegram bot opens); finding secrets, which stays with gitleaks; finding inflected or misspelled forms of a word; a new service or dependency.
- Assumptions:
  - A1: a binary file's content is not searched, only its name. If wrong: a personal detail inside an image or archive passes, and a behaviour and code for reading such files are added
  - A2: the check covers what a contributor commits and pushes from a clone with the hooks installed; a clone without them is covered only by CI's shape check. If wrong: an enforcement that does not depend on local installation has to be designed, which cannot use the private list in the repository
  - A3: the private list is never given to CI, not even as a repository secret. If wrong: criterion 12 grows to private words and the output rules apply to a public CI log
  - A4: a pushed tag's name and an annotated tag's message are not checked, since the criteria name commits and the branch name only. If wrong: a word in a tag is published and the push check is extended

## Existing documents

- `docs/specs/dev-checks.spec.md`: `make check`, the gitleaks commit hook (DEV-B4), CI and its full-history secret scan (DEV-B5, DEV-B6). States nothing about personal details, push or commit-message hooks, or a text command.
- `docs/adr/scan-for-secrets-with-gitleaks.adr.md`: gitleaks in pre-commit and in CI; false alarms are allowed by `.gitleaks.toml` or a `gitleaks:allow` comment. Has "no secret or personal data" as a constraint; no criterion contradicts it.
- `docs/specs/evaluation.spec.md` (EVAL-B4): text compared without letter case or Polish diacritics, for evaluation expectations only.
- `docs/specs/speaker-setup.spec.md` (SPS-B3 to SPS-B5): secrets file that git does not see and an example with placeholders; nothing about personal details.
- `docs/specs/overview.spec.md` (SYS-B4): the example environment file holds no real value.
- No research note or earlier spec covers a check for personal details.

## Uncertainties

- U1 failures: when a shape is found, or an author or committer address is refused, may the output show the matched value, or only its kind and place? Shapes what every refusal says; criterion 5 forbids "the text around a finding" and does not say whether a matched shape is part of it. Route: owner
- U2 failures: what stands for the place of a finding in a file or branch name that itself holds the word? Detail of the refusal's wording; criterion 5 already fixes that the kind is said and the name is not printed. Route: plan
- U3 existing behaviour: commit messages added by tools carry addresses that criterion 6 refuses (GitHub's Dependabot, configured in `.github/dependabot.yml`, is understood to sign off with a `github.com` address; not read in the repository). Is such a pull request to fail CI, or is the address allowed? Shapes what CI refuses and whether an allowance covers messages. Route: owner
- U4 names: what does a reviewed allowance in the repository cover (one line of a file, or a value wherever it stands, including a commit message or branch name)? Shapes the behaviour of criterion 11 and whether findings in messages can be allowed at all. Route: owner
- U5 failures: when the environment variable names a file that does not exist, is that "no list" (criterion 9, passes) or a failure? Shapes whether a mistyped path silently drops the private check. Route: owner
- U6 dependencies: does pre-commit's push stage give the check every ref and commit of a push, including a push of several branches and a new branch name on commits the remote already has? It is understood to hand hooks one ref only and to run none when there is no new commit, which would miss criterion 2's branch name; verify in pre-commit's source. Shapes whether the push check can run through pre-commit or needs a git hook of its own. Route: source
- U7 actors: do merges, cherry-picks, reverts and rebases count as "a commit" of criterion 1, given that git does not run the pre-commit hook for all of them and the push check would still see them? Shapes which events the commit refusal names. Route: source
- U8 data: how does the check join an added line with its neighbours to find a phrase over a line break? Detail of the search; criteria 1 and 2 name added lines. Route: plan
- U9 terms: which diacritic foldings count, in particular letters that Unicode does not decompose (EVAL-B4 handles the Polish ones)? Detail of the matching. Route: plan
- U10 names: the command's name, the environment variable's name, the default list path and the mark by which an entry asks to match inside words. Detail; the spec writer and plan pick them. Route: plan
- U11 limits: which entries "cannot be used" (for example one with no letter or digit)? Detail of the list's validation. Route: plan
- U12 terms: which user names count as "made-up and container users" (tracked files use `/home/pi`, `/home/gateway` and `/home/nonroot`), which forms count as a placeholder host or address, and are subdomains of the allowed domains allowed (tracked tests use them)? Detail of the shape rules. Route: plan
- U13 life cycle: how do existing clones, which installed only the commit hook, get the message and push hooks, and what does a run over all files check? Detail of installation. Route: plan
- U14 limits: what commit and list size is "a normal commit" for criterion 15's two seconds, and how is it measured? Detail of verification. Route: plan

## Gaps

- G1 spec gap: the private word list (format, default place, environment variable, refusal inside the repository, unreadable or unusable entries, absent or empty list). Owner `docs/specs/dev-checks.spec.md`. Searched `.tempergraph/capabilities.md` and `docs/specs/` for "private", "personal", "word list": nothing. Findable
- G2 spec gap: how a listed word is matched in text (case, diacritics, phrases, parts of words). Owner `docs/specs/dev-checks.spec.md`. Searched `docs/specs/` for "diacritic", "word": only EVAL-B4, which is about evaluation expectations. Findable
- G3 spec gap: refusing a commit for personal details in added lines, file names or message. Owner `docs/specs/dev-checks.spec.md`; DEV-B4 covers secrets only. Findable
- G4 spec gap: refusing a push for personal details in new commits or the branch name. Owner `docs/specs/dev-checks.spec.md`. Searched for "push": only CI on pushes to `main`. Findable
- G5 spec gap: a command that checks a text from a file or standard input. Owner `docs/specs/dev-checks.spec.md`. Searched the capability list for "check": no such command. Findable
- G6 spec gap: a check's output holds no listed word and no surrounding text, on failures too. Owner `docs/specs/dev-checks.spec.md`; DEV-B4 only redacts secrets. Findable
- G7 spec gap: personal shapes (email address, Tailscale host, MAC address, home folder path) and what is excepted. Owner `docs/specs/dev-checks.spec.md`. Searched `docs/specs/` for "email", "address", "tailnet", "MAC": nothing on refusing them in the repository. Findable
- G8 spec gap: refusing an author or committer address at commit and push. Owner `docs/specs/dev-checks.spec.md`. Searched for "author", "committer": nothing. Findable
- G9 spec gap: allowing a false alarm on a shape by a reviewed line. Owner `docs/specs/dev-checks.spec.md`; the gitleaks allowance is stated only in the decision record. Findable
- G10 spec gap: CI checking the shapes in a pull request's commits. Owner `docs/specs/dev-checks.spec.md`; DEV-B5 and DEV-B6 cover the code checks and secrets. Findable
- G11 spec update: the capability's purpose and dependencies name a secret scan only, and no behaviour states what the setup documentation and `CLAUDE.md` say about installing the hooks, writing the list and checking texts. Owner `docs/specs/dev-checks.spec.md`. Findable
- G12 spec gap: the time a commit check takes. Owner `docs/specs/dev-checks.spec.md`. Searched `docs/specs/dev-checks.spec.md` for "seconds": nothing. Findable
- G13 decision needed: where the private list lives and why, as a new record beside the gitleaks one. Searched `docs/adr/` for "personal", "private": only the constraint in `scan-for-secrets-with-gitleaks.adr.md`. The task states the choice. Findable

## Owner decisions

- U1: When the check refuses a personal shape or a commit address, what may its output show?
  - Options: a) only the kind of finding and its place; b) also the matched value in masked form
  - Default: a
  - If wrong: a person has to open the file or the commit to see what was matched
- U3: A commit message written by a tool holds an address that the shape check refuses (for example Dependabot's sign-off). What happens to such a pull request?
  - Options: a) CI fails it, as any other; b) the known tool address is allowed by a reviewed line in the repository; c) CI skips the messages of commits by tool accounts
  - Default: b
  - If wrong: a tool's address that should have been refused stays allowed until the line is removed
- U4: What does a reviewed allowance for a shape cover?
  - Options: a) the one file line that carries a mark; b) an exact value listed in an allow file, wherever it is found, messages and branch names too
  - Default: b
  - If wrong: an allowed value passes in places nobody reviewed
- U5: The environment variable names a list file that does not exist. What does the check do?
  - Options: a) fails and says that the named file is missing; b) treats it as no list, warns and checks shapes only
  - Default: a
  - If wrong: a machine or container that sets the variable without a file cannot commit until the variable is unset

## Route

- Deliver: code
- Route: discovery
