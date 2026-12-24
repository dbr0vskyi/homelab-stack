# Personal details

## Purpose

The check for personal details finds in a text what a public repository must not hold, and says where it is without repeating it. A personal detail is a word or phrase of the word list, which is private to the household and stays outside the repository, or a value of one of four shapes that the repository does not allow (PERS-B10). The shapes are personal whatever they hold: an email address, a Tailscale host name, a hardware address and a home folder path.

## Depends on

- Outside: git, which says whether it ignores a file

## Does not own

- When a commit, a push, a text or a pull request is checked, and what is refused then: `dev-checks.spec.md`
- Finding passwords, keys and tokens: `dev-checks.spec.md`

## Behaviours

### PERS-B1 The word list is one file of the user

WHEN the check runs THE check SHALL take the word list from the file that the environment variable `PRIVATE_WORDS_FILE` names, or, when that variable is not set or is empty, from `~/.config/homelab/private-words.txt` in the user's home folder.

- GIVEN `PRIVATE_WORDS_FILE` is empty and the file in the home folder holds `zorvex` WHEN a text holding `zorvex` is checked THEN a private word is reported
- GIVEN `PRIVATE_WORDS_FILE` names another file WHEN a text is checked THEN a word of that file is reported, and a word that only the file in the home folder holds is not

### PERS-B2 Each line of the list holds one entry

WHEN the check reads the word list THE check SHALL take as one entry each line that holds more than white space and a comment, without that comment and the white space at either end, where a comment starts at a `#` that begins the line or follows white space.

- GIVEN the line `zorvex  # a neighbour` WHEN the list is read THEN the entry is `zorvex`
- GIVEN the line `zorvex#9` WHEN the list is read THEN the entry is `zorvex#9`
- GIVEN a blank line and a line that begins with `#` WHEN the list is read THEN neither gives an entry

### PERS-B3 Letter case and diacritics make no difference

WHEN a text holds the word or phrase of an entry, in any letter case and with or without diacritics, THE check SHALL report a private word.

- GIVEN the entry `zórvex` WHEN a text holds `ZORVEX` THEN it is reported
- GIVEN the entry `zorvex` WHEN a text holds `Zórvex` THEN it is reported

### PERS-B4 A phrase is found across its separators

WHEN a text holds, in their order, the parts that an entry's spaces, hyphens and underscores separate, each joined to the next by one or more spaces, tabs, line breaks, hyphens or underscores, THE check SHALL report a private word.

- GIVEN the entry `velvet otter` WHEN a text holds `Velvet_Otter` or `velvet-otter` THEN it is reported
- GIVEN the same entry WHEN `velvet` ends one line and `otter` begins the next THEN it is reported
- GIVEN the same entry WHEN a text holds `velvet, otter` THEN nothing is reported

### PERS-B5 A part of a longer word is not reported

WHEN an entry stands in a text only as a part of a longer word, a word being a run of letters and digits, THE check SHALL report nothing for it, unless the entry begins with `*`, a mark that is no part of the word and asks for it to be found inside longer words too.

- GIVEN the entry `zor` WHEN a text holds `zorvex` or `zor7` THEN nothing is reported
- GIVEN the entry `*zor` WHEN a text holds `zorvex` THEN a private word is reported
- GIVEN the entry `zor` WHEN a text holds `my_zor.txt` THEN it is reported

### PERS-B6 An email address is a personal shape

WHEN a text holds an email address other than `noreply@anthropic.com` and those at `example.com`, `example.org`, `example.net` and `users.noreply.github.com` THE check SHALL report an email address.

- GIVEN no word list WHEN a text holds an address at another domain THEN it is reported
- GIVEN a text that holds `nobody@example.org` WHEN it is checked THEN nothing is reported

### PERS-B7 A Tailscale host name is personal

WHEN a text holds a Tailscale host name, which ends in `.ts.net`, and one of its names before that ending is neither written in angle brackets nor listed by the check as a placeholder THE check SHALL report a Tailscale host name.

- GIVEN a host name with the machine and the tailnet written out WHEN a text holds it THEN it is reported
- GIVEN the form of the setup guide, with `pi-name` and `tailnet-name` each in angle brackets, WHEN a text holds it THEN nothing is reported
- GIVEN the ending `.ts.net` with no name before it WHEN a text holds it THEN nothing is reported

### PERS-B8 A hardware address is personal

WHEN a text holds a hardware (MAC) address, six pairs of hexadecimal digits joined by `:` or by `-`, THE check SHALL report a hardware address.

- GIVEN six such pairs joined by `:` WHEN a text holds them THEN they are reported
- GIVEN five such pairs WHEN a text holds them THEN nothing is reported

### PERS-B9 A home folder path with a user name is personal

WHEN a text holds a path under `/Users/` or `/home/` with a user name that the check does not list as made up or as a container's user THE check SHALL report a home folder path.

- GIVEN a path under `/home/gateway`, the user of one of the stack's containers, WHEN a text holds it THEN nothing is reported
- GIVEN a path under `/home/` with a user name that the check does not list WHEN a text holds it THEN it is reported
- GIVEN `~/.config/homelab` or `/home/` with nothing after it WHEN a text holds it THEN nothing is reported

### PERS-B10 A reviewed line allows a value of a shape

WHEN an entry of `.allowed-shapes`, a tracked file at the repository's root that is read as the word list is (PERS-B2), is a value of a personal shape THE check SHALL make an exception for that value and report it in no file, file name, commit message, author's or committer's address, branch name or other text.

- GIVEN an entry is an address WHEN a commit adds it to a file and names it in its message THEN neither is reported
- GIVEN the same file WHEN a text holds another address at the same domain THEN that one is reported
- GIVEN the file allows the home folder of one user name WHEN a text holds a path to a file under it THEN nothing is reported

### PERS-B11 No line allows a listed word

WHEN a line of `.allowed-shapes` holds a word of the word list THE check SHALL report that word wherever it stands, as it does without that line.

- GIVEN an allowed address whose part before the `@` is a listed word WHEN a text holds the address THEN a private word is reported and no email address
- GIVEN a listed word written as a line of `.allowed-shapes` WHEN that line is checked THEN a private word is reported

### PERS-B12 A merge adds only what none of its parents holds

WHEN a commit that is checked has two or more parents THE check SHALL count as added by it only the lines and file names that none of its parents holds.

- GIVEN a merge that brings in from the other branch a line with an email address WHEN the merge commit is checked THEN nothing is reported for that line
- GIVEN a merge whose resolved conflict writes a line with a listed word that neither parent holds WHEN the merge commit is checked THEN a private word is reported

### PERS-B13 A report names the kind and the place

WHEN the check reports a personal detail THE check SHALL name its kind and its place, which is the file and line, the commit's message, a file name, the branch name, the author's or committer's address or the line of a given text, with the commit too for a push or a pull request.

- GIVEN a listed word on line 4 of an added file WHEN the commit is refused THEN the output says that a private word was found and names the file and line 4
- GIVEN an email address in the message of the second of two pushed commits WHEN the push is refused THEN the output names an email address, that commit and its message

### PERS-B14 The output repeats nothing of what was found

WHEN the check writes output, whether it passes, refuses or fails, THE check SHALL write no word of the word list, no value of a personal shape that it found and no text around either of them.

- GIVEN a listed word in the name of an added file WHEN the commit is refused THEN the output names a file name as the place and does not hold the name
- GIVEN a refusal for an email address WHEN its output is read THEN it holds neither the address nor the rest of its line
- GIVEN an error of the check itself while it reads a line with a listed word WHEN it ends THEN it exits with a non-zero code and its output holds neither the word nor the line

### PERS-B15 Without a list the check says that only shapes were checked

WHEN the word list holds no entry, or `PRIVATE_WORDS_FILE` is not set or is empty and there is no file at `~/.config/homelab/private-words.txt`, THE check SHALL write one line saying that only personal shapes were checked and that the list belongs at that path or in the file that the variable names.

- GIVEN no list WHEN a commit with no personal detail is checked THEN it passes and the output holds that line
- GIVEN a list of comment lines only WHEN a commit that adds a value of a personal shape is checked THEN that line is written and the value's kind is reported

### PERS-B16 A named list that is missing stops the check

WHEN `PRIVATE_WORDS_FILE` names a file that does not exist THE check SHALL fail and say that the file the variable names is missing.

- GIVEN `PRIVATE_WORDS_FILE` names a file that does not exist WHEN a commit is checked THEN it is refused and the output names the variable and not the path
- GIVEN `PRIVATE_WORDS_FILE` is empty and there is no file in the home folder WHEN a commit is checked THEN the check does not fail for that (PERS-B15)

### PERS-B17 A list that cannot be read stops the check

WHEN the word list exists and cannot be read as UTF-8 text THE check SHALL fail and say so, with the line number when a line is the cause.

- GIVEN a list that the user has no right to read WHEN a commit is checked THEN it is refused
- GIVEN a list whose third line is not UTF-8 WHEN it is read THEN the check fails and names line 3

### PERS-B18 An entry that cannot be used stops the check

WHEN an entry of the word list holds no letter or digit, or ends with `*`, which is a mark only at the start of an entry, THE check SHALL fail and name the number of that entry's line.

- GIVEN line 2 of the list holds only `***` WHEN a commit is checked THEN it is refused, and the output names line 2 and not what the line holds
- GIVEN line 2 holds `*a7` WHEN the list is read THEN the entry is used
- GIVEN line 2 holds `zorvex*` WHEN the list is read THEN the check fails and names line 2

### PERS-B19 A list inside the repository must be ignored by git

WHEN the word list lies inside the repository that is being checked and git does not ignore it THE check SHALL refuse to run and say that the list lies inside the repository.

- GIVEN `PRIVATE_WORDS_FILE` names a new file in the clone that no ignore rule covers WHEN a commit is checked THEN it is refused and the output says why
- GIVEN the named file lies in a folder of the clone that git ignores WHEN a commit is checked THEN it is read as the word list

## Acceptance criteria

- PERS-AC1 (PERS-B1): With `PRIVATE_WORDS_FILE` unset or empty the check reads `~/.config/homelab/private-words.txt`, and with it set it reads the named file only
- PERS-AC2 (PERS-B2): A list with an entry followed by a comment, an entry with a `#` inside a word, a comment line and a blank line gives two entries, without the comment
- PERS-AC3 (PERS-B3): An entry is found in a text that writes it in another letter case and with or without diacritics
- PERS-AC4 (PERS-B4): A two-word entry is found joined by a space, a hyphen, an underscore and a line break, and is not found with a comma between its words
- PERS-AC5 (PERS-B5): An entry is not found inside a longer word, is found there when it begins with `*`, and is found between underscores
- PERS-AC6 (PERS-B6): With no list, an address at another domain is reported, and addresses at the four allowed domains and `noreply@anthropic.com` are not
- PERS-AC7 (PERS-B7): A `.ts.net` host name with both names written out is reported, and one with its names in angle brackets is not
- PERS-AC8 (PERS-B8): Six pairs of hexadecimal digits joined by `:` or by `-` are reported, and five pairs are not
- PERS-AC9 (PERS-B9): A path under `/Users/` or `/home/` with a user name that the check does not list is reported, and the home folder of a container's user is not
- PERS-AC10 (PERS-B10): A value that is an entry of `.allowed-shapes` is reported in no file, file name, commit message, commit address, branch name or text, and another value of that shape still is
- PERS-AC11 (PERS-B11): A listed word that `.allowed-shapes` holds is still reported
- PERS-AC12 (PERS-B12): A merge commit is not reported for a personal detail that a parent holds, and is reported for one that its resolved conflict writes
- PERS-AC13 (PERS-B13): For a detail in an added line, in a commit message and in a branch name, the output names the kind and the file and line, the message or the branch
- PERS-AC14 (PERS-B14): No output of a refusal or of a failure of the check holds a listed word, a found value or another part of the line it stands in, and a file or branch name that holds one is not printed
- PERS-AC15 (PERS-B15): With no list, and with a list of no entry, a commit without a personal detail passes and one line says that only shapes were checked and where the list belongs
- PERS-AC16 (PERS-B16): With `PRIVATE_WORDS_FILE` naming a missing file the check fails and says that the named file is missing
- PERS-AC17 (PERS-B17): A list that cannot be read makes the check fail
- PERS-AC18 (PERS-B18): A list with a line of punctuation only, and one with an entry that ends with `*`, makes the check fail, with the line number and without the line
- PERS-AC19 (PERS-B19): A list inside the clone that git does not ignore makes the check refuse to run and say why, and an ignored one is read
