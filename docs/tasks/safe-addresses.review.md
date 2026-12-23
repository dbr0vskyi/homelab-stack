# Review: safe-addresses

## Findings

1. `src/homespeaker/brain/web_addresses.py:200` blocking: wrong result. `_authority` splits at the first `://` also when the address has no scheme of its own, so a bare or `www.` address that carries another in its path or query takes the inner one's host (`_END` does not split there after `/` or `=`). A person who writes `www.example.net/share?u=https://example.org/x` or `web.archive.org/web/2026/https://example.org/a` gets `example.org` as their host and not the host they wrote: after text of the web a task that names their host is refused, and one that names the inner host opens it (criterion 3, BADDR-B3). In a task, with the person's host `example.org`, `example.org/r?to=https://example.net/b` is read as `example.net` and the person's own address is cut out of the words (BADDR-B5). The test of nested addresses (`tests/test_brain_web_addresses.py`, `test_each_address_is_judged_by_its_own_host`) gives the outer address a scheme or nests a `www.` one, so it does not reach this.
2. `src/homespeaker/brain/service.py:264` not blocking: a brain that stalls, after it took a request, past both its own wait and the client's 15 further seconds can find the expired wait and the given-up byte in the same turn of the loop, set `pending` first and journal the run beside the caller's entry. That is two entries where criterion 13 asks for one; BREC-B33 allows it only "in the instant in which the client gives up", which does not describe a late `pending` after a stall.
3. `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md:16` not blocking: this `Current state` line says that page reading is declared with nothing about addresses and so opens an address of any user message, which the same change makes false.

## Examined


1. `src/homespeaker/brain/web_addresses.py:217` without web text the words come back unchanged and nothing is added to the declaration of page reading
2. `src/homespeaker/brain/limits.py:384` each request of the answering model is read before it is sent, summary included, and `holds_web_text` counts whatever it does not know; the tests of a report, a restart, a second task and a summary are in `tests/test_brain_web_addresses.py`
3. `src/homespeaker/brain/web_addresses.py:218` only hosts read from the person's messages can be named; the host of a scheme-less address that carries another address is read wrongly (finding 1)
4. `src/homespeaker/brain/web_addresses.py:220` addresses of other hosts are cut out, and with no named host the sentence to search first is added and page reading refuses user messages
5. `src/homespeaker/brain/tasks.py:385` a background task takes over at its start what the chat's last request held, and `src/homespeaker/brain/web_addresses.py:276` keeps it held for every research task of it
6. `src/homespeaker/brain/limits.py:433` a voice question has no research task, so its page reading is sent with the addresses of user messages refused
7. `tests/test_brain_web_addresses.py:841` only what the researcher may open and is told is shown here; the answers of the real models are the operator's check and were not examined
8. `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md:98` the risk names the protection and what stays open, a link that the person opens included
9. `src/homespeaker/brain/client.py:70` one limit of the wait and 15 seconds covers connecting, sending and reading, and the connection is closed or aborted when it ends
10. `tests/test_brain_client.py:244` a reply after the wait and within the margin is returned as it was sent
11. `docs/specs/brain-client.spec.md:5` says why a caller without `wait_seconds` waits as long as the connection is open, and `src/homespeaker/brain/client.py:70` sets no limit then
12. `src/homespeaker/brain/client.py:79` a caller's cancel does not count as the limit expiring, so the connection is closed without the given-up byte and the service stops the run
13. `src/homespeaker/brain/service.py:656` a run whose client gave up is left to the caller unless it was already `pending` (finding 2); `src/homespeaker/gateway/turn.py:315` the gateway adds its entry for the reply of a brain that cannot be reached

## Earlier review

1. `src/homespeaker/brain/web_addresses.py:68` blocking: wrong result. An address without a scheme gives no person's host when the sign before it is not in `_BEFORE_A_HOST`, for example `**www.example.org**`, `*example.org/page*`, `the docs—www.example.org` or `»www.example.org«`. The code itself treats `*` and `_` as markdown around an address, and `—` and `»` as ends of one. A later task that names that host, after text of the web, gets `url_sources` refused instead of `allowed_domains`, so the person's page cannot be read (criterion 3, BADDR-B3). The tests cover `**https://...**` only, which has a scheme. Visit: built
2. `src/homespeaker/brain/web_addresses.py:199` blocking: wrong result. `_names` counts `_` as part of a name, while `_addresses` treats it as italics. With the person's host `www.example.org` and the task words `Read _www.example.org_` (or `__https://example.org__` for `example.org`), the host is not "named", so page reading is refused. `_without_other_addresses` still keeps the address, because its host is one of the person's. The researcher then gets an address in the text together with "Search first", which breaks criterion 4 (none of the usual form is left) and BADDR-B3. Visit: built
3. `docs/specs/telegram-bot.spec.md:269` not blocking: the line speaks of "the 60 seconds that the bot waits for a reply". With BASK-B19 the bot now waits up to 75 seconds, as the changed comment in `docker-compose.yml` says, and the spec was not updated.
4. `tests/test_gateway_compose.py:266` not blocking: the test only asks for a stop grace period above `bot.WAIT_SECONDS`. It would still pass with a period shorter than the 75 seconds the bot can now wait, or than the four waits in a row that the Compose comment counts.
