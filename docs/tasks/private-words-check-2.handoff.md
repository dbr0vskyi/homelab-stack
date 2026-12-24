# Hand-off: private-words-check-2

## Problem

The repository is public, and personal details of the household that reach a commit, a branch name or a pull request cannot be called back. A check has to refuse them at commit, at push, for a text on demand and, for the shapes only, in CI, and must not repeat them in its own output.

## Gaps closed

- G1: `docs/specs/personal-details.spec.md` (PERS-B1, PERS-B2, PERS-B15 to PERS-B19)
- G2: `docs/specs/personal-details.spec.md` (PERS-B3, PERS-B4, PERS-B5)
- G3: `docs/specs/dev-checks.spec.md` (DEV-B13), with `docs/specs/personal-details.spec.md` (PERS-B12) for merges
- G4: `docs/specs/dev-checks.spec.md` (DEV-B16, DEV-B17), resting on `docs/research/commit-and-push-hooks.rsrch.md`
- G5: `docs/specs/dev-checks.spec.md` (DEV-B18)
- G6: `docs/specs/personal-details.spec.md` (PERS-B13, PERS-B14)
- G7: `docs/specs/personal-details.spec.md` (PERS-B6 to PERS-B9)
- G8: `docs/specs/dev-checks.spec.md` (DEV-B14, DEV-B15), resting on `docs/research/commit-addresses.rsrch.md`
- G9: `docs/specs/personal-details.spec.md` (PERS-B10, PERS-B11)
- G10: `docs/specs/dev-checks.spec.md` (DEV-B19)
- G11: `docs/specs/dev-checks.spec.md` (Purpose, Depends on, DEV-B22, DEV-B23)
- G12: `docs/specs/dev-checks.spec.md` (DEV-B20)
- G13: `docs/adr/private-word-list-outside-every-clone.adr.md`

Criterion 13 of the task, which has no gap row, is DEV-B21. Criterion 16 is DEV-B1.

## Uncertainties closed

- U1: Assumed: default a of the note's owner decision: a refusal shows the kind and the place, never the matched value (PERS-B14). If wrong: a person has to open the file or the commit to see what was matched.
- U3: Assumed: default b: the tool's address is allowed by a line of `.allowed-shapes` (PERS-B10, DEV-AC22). If wrong: a tool's address that should have been refused stays allowed until the line is removed.
- U4: Assumed: default b: an allowance is an exact value in an allow file, wherever that value stands (PERS-B10). If wrong: an allowed value passes in places nobody reviewed.
- U5: Assumed: default a: a variable that names a missing file makes the check fail (PERS-B16). If wrong: a machine or container that sets the variable without a file cannot commit until the variable is unset.
- U6: Answered: no. pre-commit 4.7.0 (`uv.lock`, lines 1556-1557) hands its push hooks one ref and runs none when no commit is new (`docs/research/commit-and-push-hooks.rsrch.md`, F2, F3). DEV-B16 and DEV-B17 therefore need what git itself writes to the push hook; how that hook is installed is the plan's.
- U7: Answered: git runs hooks that can refuse for `git commit` and `git merge`; cherry-pick, revert and rebase make most of their commits without them (`docs/research/commit-and-push-hooks.rsrch.md`, F5, F6). The commit refusal names `git commit` and `git merge` (DEV-B13, DEV-B14), and the push refusal covers the rest (DEV-B16).

## Changed documents

- `docs/specs/personal-details.spec.md`: new
- `docs/specs/dev-checks.spec.md`: Purpose, Depends on, Does not own, DEV-B13 to DEV-B23, DEV-AC13 to DEV-AC24
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/adr/private-word-list-outside-every-clone.adr.md`: new
- `docs/research/commit-and-push-hooks.rsrch.md`: new
- `docs/research/commit-addresses.rsrch.md`: new
- `docs/tasks/private-words-check-2.handoff.md`: new

## Decisions

The run made no pause, so each owner decision of the note takes its default:

- U1: default taken a (only the kind of finding and its place)
- U3: default taken b (the known tool address is allowed by a reviewed line)
- U4: default taken b (an exact value in an allow file, wherever it is found)
- U5: default taken a (the check fails and says that the named file is missing)

Chosen in discovery, where the note leaves the choice to the spec writer or the plan:

- The names: the variable `PRIVATE_WORDS_FILE`, the default list `~/.config/homelab/private-words.txt`, a leading `*` for "inside words too", the allow file `.allowed-shapes`, the command `make text-check` with an optional `FILE`.
- The list's form: UTF-8, one entry per line, a comment from a `#` that begins a line or follows white space, so that a comment after an entry cannot silently become part of it.
- The check for personal details has a spec of its own, `personal-details.spec.md`, and `dev-checks.spec.md` says where it runs: together they would have passed the 30 KB a spec may have.

## Inferred behaviours

- PERS-B12: a merge is not reported for what a parent already holds. Source: the task's fact that only what is new is checked (`docs/tasks/private-words-check.task.md`, line 11), and the hooks that see a merge (`docs/research/commit-and-push-hooks.rsrch.md`, F5).
- PERS-B16: a named list that is missing fails the check. Source: the default of the note's decision U5.

## Open questions

- No criterion checks the author's and committer's **names** against the word list, so a listed name in `user.name` is published with every commit. Options: a) not checked, as the criteria are written; b) checked at commit and push like the address. Until answered: a
- Criterion 12 does not name addresses, so CI passes a pull request whose commits carry a private author address, which only the hooks refuse. Options: a) CI checks added lines, file names and messages only; b) CI also fails on an author's or committer's address that PERS-B6 reports. Until answered: a

## Left to the plan

- What stands for the place when the file or branch name itself holds the detail (U2; PERS-B13, PERS-B14).
- How an added line is joined with its neighbours to find a phrase over a line break, and whether a comment sign at the start of the next line breaks the phrase (U8; PERS-B4).
- Which diacritics fold, `ł` and other letters without a decomposition included (U9; PERS-B3). `folding.py` covers Polish letters only and `stops.py` uses NFKD plus `ł`.
- What a relative path or a `~` in `PRIVATE_WORDS_FILE` means, and whether `make text-check` takes one file only (U10).
- PERS-B18 takes the note's example of an unusable entry; rejecting a further form (U11) changes that behaviour.
- The listed container and made-up user names (tracked files use `/home/pi`, `/home/gateway`, `/home/nonroot`), the listed placeholder forms, whether subdomains of the allowed domains pass, and the case in which an allowed value matches (U12). Tracked tests hold addresses at subdomains of `example.org` and one at a `.test` domain.
- Strings shaped like an address that are none, such as an SSH remote of the form `git` at a host, and what counts as a longer run than six pairs, such as a certificate fingerprint (PERS-B6, PERS-B8).
- Existing clones have only the commit hook: the guide has to say to install again, and what a run over all files checks (U13).
- How the two seconds are measured (U14); DEV-B20 gives the sizes. `tests/test_trams_speed.py` times a command three times and takes the fastest.
- A push that only deletes a remote branch publishes nothing; it has to be let through, so that a published name can be removed.
- What "the remote does not have" means with stale tracking refs, a remote given as a URL, or an empty remote, where older commits that hold details would all be new.
- What a commit adds when it is amended: the staged difference leaves out what the amended commit already added.
- The message file a commit hook gets also holds git's comment lines and, with `git commit -v`, the diff, which name removed text and files; only what becomes the message is the commit's message (PERS-B13, DEV-B13).
- An added line or a message that is not UTF-8 text.
- A moved line, a copied file or a rebased old commit counts as added, and is refused if it holds a detail.
- Which version of `.allowed-shapes` is read at commit, at push and in CI (staged, work tree or pushed commit).
- pre-commit hides the output of a passing hook and skips a hook with no matching file unless told otherwise (research F4): PERS-B15 needs its line shown, and a commit that only deletes or renames must still be checked.
- Other hooks print file names (the end-of-file, whitespace and ruff hooks), also a name that holds a listed word.
- The check's own fixed words may be listed words, and the list's own path holds a user name: print `~`, not the expanded path (PERS-B14). `make` echoes recipe lines and reads `FILE` from the environment too.
- `make text-check` or a hook run outside a repository, and a list that lies in another worktree of the same clone (PERS-B19).
- `CLAUDE.md` says settings come only from `homespeaker.settings.Settings`. The plan says whether `PRIVATE_WORDS_FILE` is one; if it is, CFG-B2 and CFG-B6 of `settings.spec.md` change.
- mypy covers `src` and `tests` only, so code placed elsewhere is not type-checked.
- CI: the merge commit that GitHub makes for a pull request run is not one of the commits the pull request brings, and no branch name may reach a shell line (the `check` job passes the base branch through `env`).
- A commit made on GitHub's website is understood to carry a committer address at `github.com`; no page read confirms it. It reaches the push check only when pushed to a remote that lacks it.
- Test data for shapes has to be built at run time or listed in `.allowed-shapes`, or the tracked tests fail DEV-B21 and CI.
- `--no-verify`, pre-commit's `SKIP` variable, or a clone without hooks leaves only CI's shape check.

## Reach

- `.pre-commit-config.yaml` (lines 1-40): holds the commit hooks; it has no `commit-msg`, `pre-merge-commit` or push hook and no `default_install_hook_types`.
- `tests/test_dev_checks.py` (lines 100-150): reads the hook configuration and the CI workflow and asserts the gitleaks hook and jobs.
- `.github/workflows/ci.yml` (lines 3-74): runs on pull requests; the `check` job already checks out the full history.
- `README.md` (lines 16-23): gives `pre-commit install` as the secret scan.
- `.gitignore` (lines 83-84): ignores `private/`, so a list there passes PERS-B19.
- `src/homespeaker/evaluation/folding.py` (lines 6-25, 51-53): an existing fold for Polish letters only.
- `src/homespeaker/trams/stops.py` (lines 66-71): an existing fold that drops combining marks and maps `ł`.
- `src/homespeaker/evaluation/scores.py` (lines 105-121): runs git without a shell and verifies a base ref before use.
- `scripts/lib/tailscale.sh` (lines 437-438): holds the bare ending `.ts.net`, which is no host name.
- `tests/test_brain_web_addresses.py` (lines 236-238, 313-314, 413-415): tracked addresses that the email shape meets.
- `config/systemd/README.md` (lines 22-24): tracked `/home/pi` paths.

## Reading list

- `docs/specs/personal-details.spec.md` (PERS-B1 to PERS-B19, PERS-AC1 to PERS-AC19): what is found, allowed and reported.
- `docs/specs/dev-checks.spec.md` (DEV-B4, DEV-B12 to DEV-B23, DEV-AC13 to DEV-AC24): where the check runs and what the documents say.
- `docs/research/commit-and-push-hooks.rsrch.md` (F1 to F6): which hooks see which commits and refs.
- `docs/research/commit-addresses.rsrch.md` (F1 to F3): the text of the address refusal and Dependabot's sign-off.
- `docs/adr/private-word-list-outside-every-clone.adr.md` (Decision, Risks): why the list is where it is.
- `.pre-commit-config.yaml` (lines 1-40): the hooks to extend.
- `.github/workflows/ci.yml` (lines 3-74): where the shape check of a pull request goes.
- `Makefile` (lines 1-34): where `text-check` goes.
- `tests/test_dev_checks.py` (lines 100-150): tests that read the hook and CI configuration.
- `pyproject.toml` (lines 40-57, 89-96, 111-122): entry point, dev dependencies, mypy's files, tests without network.
- `docs/setup-guide.md` (lines 40-47): the install commands to extend.
- `README.md` (lines 16-23): the comment on the install command.
- `CLAUDE.md` (lines 13-34): commands and rules to extend.
- `.gitignore` (lines 83-84): the ignored `private/` folder.
- `src/homespeaker/evaluation/folding.py` (lines 6-25): one way to fold letters.
- `src/homespeaker/trams/stops.py` (lines 66-71): the other way.
- `tests/test_trams_speed.py` (lines 82-108): the precedent for a timed criterion.
- `.github/dependabot.yml` (lines 1-84): the commits that CI will meet from Dependabot.
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B6): the lists of settings that change if `PRIVATE_WORDS_FILE` becomes one.
