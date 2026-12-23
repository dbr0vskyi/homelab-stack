# How can a program keep one GitHub issue per subject, without duplicates, with a token for one repository?

## Problem statement

The Telegram bot is to open an issue for a missing ability, reopen it later and never open a second one, with a token of its own (`docs/specs/ability-issues.spec.md`). What GitHub's REST API offers for that, what the token needs and what can make a second issue appear is decided by GitHub, not by this repository.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| REST API endpoints for issues | docs | <https://docs.github.com/en/rest/issues/issues> |
| Permissions required for fine-grained personal access tokens | docs | <https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens> |
| Managing your personal access tokens | docs | <https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens> |
| Getting started with the REST API | docs | <https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api> |
| REST API endpoints for users | docs | <https://docs.github.com/en/rest/users/users> |

## Key findings

### F1 Listing gives the open and the closed issues of a repository, pull requests among them `supported`

`GET /repos/{owner}/{repo}/issues` lists only open issues unless `state` is `closed` or `all`. It can be filtered by `creator`, gives 30 results a page and at most 100 (`per_page`, `page`), and holds pull requests too, which carry the key `pull_request`.

### F2 Creating an issue has no idempotency key `supported`

`POST /repos/{owner}/{repo}/issues` takes a `title` and a `body` and documents no key that makes a repeated request harmless. A request whose reply is lost may therefore have created the issue. The page warns that creating content too quickly may meet secondary rate limits, and lists 410 for a repository with issues turned off.

### F3 Closing and reopening are changes of one issue `supported`

`PATCH /repos/{owner}/{repo}/issues/{issue_number}` sets `state` to `open` or `closed`, with `state_reason` `reopened` among its values. Every issue that the API returns has `closed_at`, a time or null. Getting an issue gives 301 for one moved to another repository and 410 for a deleted one.

### F4 Labels need push access and are dropped without it `supported`

The page says of the labels of a new issue: "Labels are silently dropped otherwise." A label is therefore no certain mark of an issue.

### F5 A fine-grained token needs Issues read to list and Issues write to create and reopen `supported`

The permissions page puts `GET` of the issues under Issues "read" and `POST` and `PATCH` under Issues "write".

### F6 A fine-grained token can be limited to one repository, and it can expire `supported`

The token's repository access can be "Only select repositories". The page notes that "Tokens always include read-only access to all public repositories on GitHub." An expiration is set when a token is made.

### F7 Every request needs a `User-Agent` header `supported`

"Requests with no `User-Agent` header will be rejected." The page recommends a username or the name of the application.

### F8 The account of a token is named by `GET /user` `uncertain`

The response of `GET /user` holds `login`. The page does not say which permission a fine-grained token needs for it.

### F9 In a public repository a title alone does not show who opened an issue `inferred`

Anyone with a GitHub account can open an issue in a public repository, with any title. A title that code builds from fixed words is easy to guess, so a program that knows its issues by title has to check the account that opened each one (F1, `creator`).

## Conclusions

1. An issue with a fixed title can be found again by listing the repository's issues with `state=all` and the token account's login as `creator`, leaving pull requests out (F1, F8, F9).
2. A program cannot rely on the reply to a create to know that the issue exists; looking it up before creating covers a lost reply and lost local state (F1, F2).
3. A closed issue is reopened by changing its `state`, and `closed_at` tells whether a case is older or newer than the closing (F3).
4. A token limited to this one repository with "Issues: Read and write" is enough for listing, creating and reopening; it still reads public repositories, and it stops working when it expires (F5, F6).
5. A request names the program in `User-Agent`; a name such as `homespeaker` holds no personal data (F7).

## Open questions

- Whether a fine-grained token with only the Issues permission may set labels on a new issue: the page ties labels to push access and does not say more (F4).
- Whether a fine-grained token needs a permission for `GET /user` (F8). Until it is tried, the login can also be read from the `user` of an issue that the program has created itself.
