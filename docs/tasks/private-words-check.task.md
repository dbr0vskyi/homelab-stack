# A check that keeps personal details out of the public repository

The repository is public. gitleaks (DEV-B4, DEV-B6) finds keys, but not personal details: a name, an address, a place the household uses, an account number, a private email address. Such details reached earlier commits, and once pushed they cannot be called back. This task adds a check for them before each commit and each push, and a command for texts that do not go through git, such as the description of a pull request or an issue.

What is private to the household cannot be written in the repository, not even in the check. So the check has two parts: private words, read from a list outside the repository, and shapes that are personal whatever their value. Change `dev-checks.spec.md` first, and add a decision record for where the list lives and why.

Facts that shape it:

- Work happens in many git worktrees and in short-lived cloud containers, so the list has one place in the user's home folder, with an environment variable that names another file.
- Commits are made by hooks of pre-commit, by people and by agents, whose output lands in logs. The output is therefore as sensitive as the commit.
- Older commits hold personal details already, so a check of the whole history would always fail. Only what is new is checked.
- Prefer the standard library and the pre-commit setup that exists. No new service and no new dependency.

The repository is public: every word, address, number and name in code, tests and documents is made up. Tests never touch the network.

Acceptance criteria (written by Claude, not by the owner):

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
