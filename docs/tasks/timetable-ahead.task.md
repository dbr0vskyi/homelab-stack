# The day's tram timetable is there before anybody asks

The first tram question of a day downloads the timetable (TRAM-B27), so that person waits for the download and for the building of the database. After this task the voice gateway does that in the background, when it starts and soon after midnight, so that a question finds today's timetable ready. The brain and the Telegram bot read the same `SPEAKER_DATA_DIR` folder in the project's Compose file and so find it as well; they are not changed.

Measured by the operator on a Mac without any download: building the database from a feed of 454,386 stop times takes 1.5 seconds of one processor. In a thread of the same process it delayed a task that wakes every 20 milliseconds by 10 milliseconds at most, so a thread is enough and no other process is needed.

- **When.** Once when the gateway starts, without delaying its start, and then five minutes after each midnight of Europe/Warsaw. A timetable that was downloaded on the current Warsaw date is not requested again (TRAM-B28), whoever downloaded it.
- **After a failure** the gateway tries again when the pause of TRAM-B36 is over, and after a second and every further failure in a row once an hour, until today's timetable is there or the next day begins. The pause holds for questions as it does today.
- **While somebody is served.** A download does not begin while a turn is running or the gateway listens for a follow-up; it begins when that has ended. A turn that begins during a download goes on as usual and does not wait for it, unless it asks about trams, which works as today (TRAM-B42).
- **It never harms the gateway.** No failure of it ends or restarts the gateway, changes its health state or is spoken. The log says at INFO that a timetable is ready, and at WARNING the kind of a failure. A gateway that is told to stop does not wait for a running download.

## Limits

- The download, its time limits, the pause after a failure and the database stay as they are: use `homespeaker.trams.timetable.load`.
- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/voice/`, the tram tool, any prompt file, any file under `evals/`, `tests/test_trams_speed.py` or the firmware. No new setting and no new dependency.
- Tests never touch the network and wait for no real clock.
- Put the criterion's label comment directly above the test's `def` line, below any decorator, with the id written out in full (`# TRAM-AC44`), not as a range.
- Every criterion of a spec that this change adds or rewords, and every old criterion of a behaviour whose words it changes, needs a test that carries its id: the run's last check looks for that. Before the code is handed over, compare the specs with the base commit and see that each such id stands above a test that is not skipped. Reword an old behaviour only where this change makes it false.
- The background download is a behaviour of its own: describe it in a new spec, `docs/specs/background-timetable-download.spec.md`, and leave the ones of `tram-timetable.spec.md` and `voice-gateway.spec.md` as they are, save where they become false.
- This repository is public: no names of hosts, users or people, and no hint at where the home is.
- `tests/test_trams_speed.py` can fail when the machine is busy.
- Run the formatter and `make check` before the code is handed over.

## Acceptance criteria

1. A gateway that starts without a timetable of the current Warsaw date in its data folder downloads it with no question asked, and connects to the speaker without waiting for it.
2. A gateway that starts with a timetable of the current Warsaw date requests nothing.
3. A running gateway downloads the new day's timetable five minutes after midnight of Europe/Warsaw, also on the two dates on which the clocks change.
4. After one failed download the gateway tries again when the pause of TRAM-B36 is over; after two or more in a row it tries once an hour; it stops trying for that date once a timetable of it is in the folder, also when another program put it there.
5. No background download begins during a turn or while the gateway listens for a follow-up; one that was due begins after it.
6. A turn that asks nothing about trams and begins during a background download is answered without waiting for the download.
7. A failure of a background download, of any kind, leaves the gateway running, connected and healthy, is not spoken, and is one WARNING line that names its kind.
8. A gateway that is told to stop during a background download ends without waiting for it, and no half-written timetable is ever read.
9. A tram question asked after a background download of the same date requests no timetable.
