# Which email addresses do GitHub and its tools put into commits, and how is the private one set?

## Problem statement

A check that refuses email addresses in a commit's identity and message meets addresses that GitHub and its tools write, and its refusal has to say how to use GitHub's private address. It blocks the refusal of a commit's address and the allowance for a tool's address (gaps G8 and G9, uncertainty U3 of private-words-check-2).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| GitHub's email addresses reference | docs | https://docs.github.com/en/account-and-profile/reference/email-addresses-reference |
| GitHub's page on setting the commit email | docs | https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address |
| A Dependabot pull request of a public repository | other | https://github.com/helm/kind-action/pull/108 |
| The repository's Dependabot configuration | code | `.github/dependabot.yml` |

## Key findings

### F1 GitHub's private address is at `users.noreply.github.com` `supported`

The reference gives `ID+USERNAME@users.noreply.github.com` for accounts made after 18 July 2017 and `USERNAME@users.noreply.github.com` for older ones.

### F2 It is switched on in GitHub's email settings and given to git `supported`

The setting is **Keep my email addresses private** under Emails. git is given the address with `git config --global user.email`, or with `git config user.email` for one repository.

### F3 Dependabot signs off its commit messages with an address at `github.com` `supported`

The message of commit `80b4f13` of the pull request ends with a `Signed-off-by: dependabot[bot]` trailer whose address is `support` at `github.com`. The repository runs Dependabot with a `chore` prefix for its messages (`.github/dependabot.yml`).

## Conclusions

1. A refusal of a commit's address can name the Emails setting, `git config user.email` and the `users.noreply.github.com` domain (F1, F2).
2. A check that reads commit messages for email addresses finds one in a Dependabot commit, at `github.com`, unless that address is allowed (F3).

## Open questions

- Which committer address GitHub's web interface writes into the commits it makes: no GitHub page that was read states it.
