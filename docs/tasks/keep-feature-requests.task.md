# Keep a feature request that a person agreed to

When the smart agent cannot do something, it shall say so and offer to note it as a feature request. This task builds the part that keeps such a request and leads it to the owner and to the issues. The offer itself, and the smart agent's tool that calls this part, follow in a task of their own.

The repository is public, and issues are built from closed lists only (`docs/specs/ability-issues.spec.md`). The words of a request are written by a model from a private chat, so nobody can promise that they hold nothing personal. They stay in the data folder and go to the owner through Telegram, never to GitHub. The issue of a request names the missing ability and nothing else about it.

The smart agent calls `homespeaker.unanswered.requests.keep(settings, title=..., what_it_should_do=..., ability=..., way_in=...)` and gets a result whose `state` is `noted`, `known` or `failed`. The name and the arguments are agreed with the program that calls it. The call may block on the disk, never on the network.

Acceptance criteria:

1. A request is kept in the data folder with its title, what it should do, the missing ability from the closed list (`other` included), the way in and the time. Only the services' user can read it, and a stop in the middle of writing leaves no half request. Title and text are cut to a fixed length.
2. The result is `noted` for a kept request, `known` when a request for the same ability other than `other` was kept before (the new one is kept too), and `failed` when it cannot be written. The call never raises for a full disk or a missing folder, and a failure is logged by its type only.
3. With a GitHub token, the bot's daily run opens or reopens the issue of the request's ability by the same rules as for an unanswered question. A question and a request for the same ability lead to one issue. A request for `other` leads to no issue.
4. No word of a request's title or text reaches GitHub, the journal, a trace or a log line.
5. The bot's daily message to the owner lists each new request once, with its title and what it should do, apart from the questions without a useful answer. It is sent also on a day with requests and no such questions, and still at most once a day.
6. Requests are kept until the owner deletes them, whatever `SPEAKER_CASE_DAYS` says, because the person asked for them to be noted. `homespeaker unanswered requests` lists them, and one or all can be deleted there. The setup guide says so.
7. `evals/case-checks.yaml` has at least 4 more made-up cases: a refusal with an offer to note a request is not answered, and the reply that a request was noted, after the person agreed, is answered. No existing expected verdict changes, and the operator measures the set with the real model.

Tests never touch the network. Tests, examples and documents use made-up requests only.
