# This copy: hardened app testers for Will's phone apps

A frozen copy of [pierridotite/mobile-agent-testers](https://github.com/pierridotite/mobile-agent-testers)
(MIT, see LICENSE and NOTICE) at the upstream commit in `UPSTREAM_COMMIT`, read line by line
before copying. Upstream changes are not pulled in automatically: update only after reading the diff.

The repo is public so GitHub's runners (including the macOS ones for iOS) are free. Everything an
outsider could see is kept to run names, timings and step names.

## What was changed from upstream

| Risk | What this copy does |
|---|---|
| Someone else starts a run, or a pushed branch reads the secrets | Only `workflow_dispatch` (people with write access). Every run waits for Will's approval (environment `approve`). All secrets are environment secrets in `testers`, which only the `main` branch can use. |
| Outside pull requests run code | Every other workflow (tests on pull requests, Pages, releases) is deleted. Fork pull request workflows need approval in the repo settings. |
| The private app repo's name shows in logs | Runs take `app: burnpage`; the repo name comes from the `APP_REPO_BURNPAGE` secret, masked in logs. |
| The app build leaks | Fetched with a fine-grained read-only token limited to the app repos (`SOURCE_REPO_TOKEN`). The APK / Simulator app is encrypted before upload and deleted by the `cleanup` job when the testers finish (1-day expiry as a backstop). |
| Screenshots, reports and build logs are public | Encrypted to `results_public.pem` before upload (upstream design). The private key is not in this repo. Results expire after 3 days; `scripts/collect_and_delete.sh` deletes the whole run after decrypting. |
| A third-party action is changed under us | Every action is pinned to a commit SHA. |
| Model spend | Dedicated Anthropic API key with its own spend limit, in the `testers` environment only. |

Upstream already: agents get only adb / simulator tools and can write only to `results/`; scripts are
restored from git before anything runs after the agent; analytics hosts are blocked in the phones;
the app id read from the build is checked before it reaches a shell.

## One-time setup (Will, in GitHub settings)

1. **Environments** (Settings > Environments): `approve` with Will as required reviewer; `testers`
   with deployment branches limited to `main`.
2. **Secrets in `testers`**: `ANTHROPIC_API_KEY`, `ARTIFACT_PASSPHRASE`, `SOURCE_REPO_TOKEN`,
   `APP_REPO_BURNPAGE` (= `DougieWilDaBeast/burn-notes`), one `APP_REPO_<NAME>` per further app.
3. **Actions settings** (Settings > Actions > General): allow GitHub actions plus the pinned
   `reactivecircus/android-emulator-runner` and `gradle/actions`; fork pull request workflows:
   require approval for all outside collaborators; workflow permissions: read-only, no pull request
   creation.
4. Make the repo public only after 1-3.

## A run

```
gh workflow run agent-testers.yml -f app=burnpage -f app_dir=. -f app_id=com.willtoforge.burnnotes \
  -f framework=expo -f android_personas=anna,malik -f ios_personas=clara,jonas
```

Approve it in the Actions tab, then after it finishes:

```
bash scripts/collect_and_delete.sh <run id> <path to results_private.pem>
```
