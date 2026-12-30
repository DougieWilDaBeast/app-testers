# App testers for WillToForge's phone apps

AI testers that use an app the way a new user would, on Android emulators and iPhone or iPad
Simulators in GitHub Actions, and write a report with screenshots. Each one plays a persona from
[personas.json](personas.json): a phone, a language, a text size and a goal.

This is a hardened, frozen copy of
[mobile-agent-testers](https://github.com/pierridotite/mobile-agent-testers) by Pierre Raffalli
(MIT, see [LICENSE](LICENSE) and [NOTICE](NOTICE)), taken at the commit in
[UPSTREAM_COMMIT](UPSTREAM_COMMIT). To use the tool for your own app, start from the original: its
[README](https://github.com/pierridotite/mobile-agent-testers/blob/9c921cbf3fcb0012d61cb6aa94cc4f94e1714cac/README.md)
has the quick start, examples and videos.

## What is different here

- Runs are started by hand, and each one waits for an approval before it begins.
- Reports, screenshots and build logs are encrypted before upload, and the key is not in this repo.
- Private app repos are read with a read-only token, and their names stay out of the public logs.
- Upstream's other workflows (tests on pull requests, Pages, releases) and its `assets/` folder are
  not here, so some pictures in the copied docs and translations don't load.
- Upstream changes are not pulled in automatically: read the diff first.

The full list, the one-time setup and lessons from past runs are in [HARDENING.md](HARDENING.md).
Read it before changing the workflow.

## Run it

```bash
gh workflow run agent-testers.yml -f app=burnpage -f app_dir=. -f app_id=com.willtoforge.burnnotes \
  -f framework=expo -f android_personas=anna,malik -f ios_personas=none
```

Approve the run in the Actions tab. When it has finished, decrypt the results and delete the run:

```bash
bash scripts/collect_and_delete.sh <run id> <path to results_private.pem>
```

Start Android and iPhone as separate runs. GitHub's free Macs are often short, and one side
shouldn't hold up the other. Godot games need `-f framework=godot` (Android only).

## Costs and limits

- GitHub's runners are free because this repo is public. Only the AI model costs money, on a
  separate key with its own spend limit.
- At most 10 Android and 5 iPhone or iPad testers run at once, which also caps how fast the key is used.
- Results expire after 3 days, so collect them soon after a run.
- Simulated phones can't judge heat, battery, sound, speech or own graphics code. Check those on a
  real device ([what these testers can't tell you](HARDENING.md#changes-after-the-copy-16-dec-2026-eisenhower-matrix--expo-sdk-58)).

## Where things are

| | |
|---|---|
| [personas.json](personas.json) | The testers |
| [briefs/](briefs/) | What they are asked to do: explore, burn a page, one task, reproduce a bug |
| [docs/configuration.md](docs/configuration.md) | Every input of the workflow (upstream's guide) |
| [docs/one-task.md](docs/one-task.md) | Count the taps one task takes |
| [scripts/](scripts/) | Tools for the testers and for collecting results |
| [tests/](tests/) | `python3 -m unittest discover -s tests`. Five fail here, on upstream files this copy leaves out (`assets/`, the GitLab file, the removed workflows) |
