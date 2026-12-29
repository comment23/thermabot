# 0.7.0 source UAT execution report

Date: 2026-11-26. Application 0.7.0; add-on candidate 0.7.0-rc.1.
This is **unpublished working-candidate QA**, not acceptance of a published image,
a real Home Assistant installation, or a stable release.

## Decision

**PASS for the executed simulated customer journeys and automated QA.**
**Complete release acceptance is not granted.** The follow-up below completed the
previously partial extended-history/ready-model customer scenarios. External installation,
live soak and Owner sign-off have not run. These exclusions must be reviewed explicitly before a shipping decision;
green automated tests do not waive the remaining gates. Nothing was committed, merged,
pushed, tagged, published or deployed during this UAT task.

## Candidate and isolation

- Baseline HEAD: `b2cb1f4d6a39cd12225bb48428188b6186007b95`, plus the uncommitted 0.7 changes.
- Tested export application-source SHA-256:
  `97b82395d828ab5ef6323fb55564fbfe6f9428a9130507fcff72483e06d5c611`.
- Working application-source SHA-256:
  `6d322d091452924911bbcbe8927f3299ea9cdcd8d4f6f7b348a7582fb047a690`.
- Both fingerprints were unchanged before/after QA. Each covers 120 application,
  package, lock and add-on manifest files, including untracked application source.
  Method: SHA-256 over sorted relative names, NUL, and each file's SHA-256 digest.
- Windows, Python 3.12.12, Playwright 1.64.1, Chromium 156.0.8078.4.
- Real application/controller/scheduler/SQLite; in-process generic HA/weather transports,
  task-owned browser contexts, no production credentials or external browser traffic.
- The export differs from working application bytes only in verified vendor CRLF checkout
  conversion. Documented Git asset bytes were restored **in the export only**; working
  assets, expected hashes and global Git settings were not changed.
- Only the tracked public `.env.example` template was copied. Actual `.env` files,
  credentials and unrelated local tooling were excluded.

## Results and reproducible commands

Run from the verified candidate export. `$py` is the approved Python 3.12 interpreter;
`$evidence` and `$scratch` alias the dedicated paths outside the repository used in the
recorded executions. Raw JUnit and coverage files retain the actual results.

```powershell
& $py -m pytest tests\unit -q --tb=short `
  --cov=thermabot.core --cov-fail-under=90 --cov-report=term:skip-covered `
  --cov-report="xml:$evidence\uat-070-final-coverage.xml" `
  --junitxml="$evidence\uat-070-unit-final.xml" --basetemp="$scratch\uat-070-unit-final"
# PASS: 611 tests; unit-only core coverage 94.76% (required >=90%).

& $py -m pytest tests\integration tests\e2e -q --tb=short `
  --junitxml="$evidence\uat-070-regression.xml" --basetemp="$scratch\uat-070-regression"
# PASS: 748 tests, including raw vendor integrity, access, controller and room regressions.

& $py -m pytest tests\uat tests\integration\test_uat_lab.py -q --tb=short `
  --junitxml="$evidence\uat-070-acceptance.xml" `
  --uat-artifacts="$evidence\uat-070-acceptance-evidence" `
  --basetemp="$scratch\uat-070-acceptance"
# PASS: 33 full-runtime customer/lab cases.
```

The lab barriers also occur in the integration selector; counts are not summed as unique
tests. All commands collected nonzero tests. The existing FastAPI/httpx deprecation
warning was recorded; it did not fail any final suite.

Additional checks: `ruff check .`, `ruff format --check .`, `mypy --strict thermabot`,
`python scripts\check_addon_config.py`, `node --check` on every application JavaScript
file, and `git diff --check`: **PASS**. Strict typing covered 56 application source files.

### Extended customer acceptance follow-up

Executed on 2026-11-26 directly against the Windows working candidate. Only lab tooling,
customer tests and UAT documentation changed; no application remediation was needed by
these checks. The explicitly listed follow-up application/package/lock/add-on scope covers
124 files; before/after SHA-256:
`d09d6c5f045a7286758202409c2bb4843bd5732b15938b524e6bae05431db730`.
Its file scope differs from the original 120-file identity, so the two digests are not
interchangeable. Raw metadata retains the file list and matching before/after identity.

```powershell
& $py -m pytest tests\uat tests\integration\test_uat_lab.py `
  tests\integration\test_room_insights_api.py tests\unit\test_room_insights.py `
  tests\e2e\test_p8_room.py -q --tb=short `
  --junitxml="$evidence\uat-070-extended-final.xml" `
  --uat-artifacts="$evidence\uat-070-extended-final-evidence" `
  --basetemp="$scratch\uat-070-extended-final"
# PASS: 81 tests in 495.29 seconds.
# 29 customer UAT + 9 lab barriers = 38 customer/lab cases; 43 room regressions.
```

These are reruns plus new cases, not 81 additional unique tests to add to the original
suite counts. All customer UAT and the newly extended lab barriers ran, not just the two
new journeys. Original 611-unit / 748-integration-E2E results remain recorded above.
Follow-up `ruff check .`, `ruff format --check .` (192 files), `mypy --strict thermabot`
(56 source files), `python scripts\check_addon_config.py` and `git diff --check`: **PASS**.

- `room-history`: 14,400 simulated minute reports through actual HA reads, controller and
  sampler, plus a current tick. Real rollups produced ten completed weekdays, each with
  1,440 samples, 100% coverage and 20 heating degree-days; five days had 96 heating minutes,
  five had 120. Both weather windows qualified: **25.0% central runtime/DD increase**.
  Persistent 73 F room / 70 F thermostat disagreement, paired 65% RH, completed short
  cycles and explicit auxiliary-heat observations produced the intended evidence-backed
  review actions. This is a deliberately constructed diagnostic fixture, not a fitted
  house model or measured savings.
- `room-model`: 4,320 simulated physical thermal reports plus a current tick. The customer
  used the normal Model refit action: adopted version 1, **230 training steps**, thermostat
  holdout **MAE 0.0087 F**. Flat tariffs stayed unavailable for shifting; distinct tariffs
  and rated-power assumptions enabled actual API/UI setback and tariff comparisons.
  Baseline/proposed runtime, cost deltas, displayed numbers and four-hour recovery labels
  agreed. No settings or climate writes resulted from comparisons.
- Ten qualifying observed Away weekdays yielded the 10:00 proposal. Cancel preserved
  settings; approval changed only the shared schedule and reached the real controller.
  Another independently monitored browser context's old approval failed with HTTP 409;
  a Member saw the proposal but could not approve it or craft an authorized mutation.
- A dated improvement showed the completed 25.0% comparison and later disclosed the
  schedule change as a confounder. The customer downloaded a verified generic backup,
  shut down the original application and booted its copy in a new marked lab. With an
  explicitly simulated clock 21 days later, comparison, settings and accounts remained
  available. This is an offline generic-copy/retention drill, not a production restore.

All **29 final runtime JSON snapshots** were audited: SHADOW, zero climate service calls
and zero blocked accidental climate requests. Phone weather/cycling and desktop validated
model comparison screenshots were inspected. Replay and restored sessions remained stopped.
Neither these minute counts nor the injected retention clock are live Watch/soak evidence.

## Customer acceptance evidence

| Playbook scope | Actual execution and disposition |
| --- | --- |
| UAT-02/05/06, 14/17, 19-24, 30/35/37, 43/45-47, 51 | Existing full-runtime first-run/restart, presence, HA faults/recovery, Watch/Stop, overrides, users, import/backup and utility-navigation journeys passed. |
| UAT-61/62/64 | Owner phone 390 px/F/light: Comfort 72-74 F; Admin desktop 1440 px/C/dark: Balanced 71-75 F; Owner tablet 768 px/F/light: Efficiency 70-76 F. Keyboard, preview, cancel, edit invalidation, apply, reload and actual next-tick controller adoption passed. Untouched 22.8 C preserved 73 F. Safety, Away, schedule, presence and stopped/SHADOW state were retained. |
| UAT-63 | Another tab's real Advanced save invalidated the preview; stale application was rejected and the intervening setting retained. Unsafe bands/deadband and edited-C behavior also passed targeted API/UI regressions. |
| UAT-65/66 | Customer mapped humidity/meter and passive equipment. Three explicitly simulated stopped runtime minutes reached history and UI: 73 F, paired 65% RH, 10.0 -> 10.2 kWh / 0.200 kWh delta. Summary, chart gaps/table, actual 24h/7d/30d selection, weekly/scheduled labels and dedicated-versus-central scope passed. |
| UAT-67 | **PASS (simulated customer evidence):** sparse-data outcomes plus qualified weather windows, persistent disagreement, paired humidity, short cycling and explicit auxiliary states/actions reached the real customer API/UI. |
| UAT-68/69 | **PASS (simulated customer evidence):** missing prerequisites and flat tariffs stayed unavailable; genuine refit/holdout and distinct tariffs enabled read-only baseline/proposed/runtime/cost/recovery comparisons. |
| UAT-70 | **PASS (simulated customer evidence):** insufficient history produced no suggestion; ten qualifying Away weekdays produced a proposal. Cancel, explicit approval, real controller adoption, stale rejection and Member denial passed. |
| UAT-71 | **PASS (simulated customer evidence):** recording/reload/restart, qualifying before/after comparison, settings-change disclosure and retention after offline-copy restore with a 21-day simulated clock passed. |
| UAT-72/73 | Member's foreign-room UI/API access and mutations denied; current playbook, journeys and pre-GitHub QA gate updated. |

All 24 page-fixture JSON evidence snapshots were audited: SHADOW, zero climate service
calls and zero blocked accidental climate requests. Screenshots were saved and phone
room-efficiency and desktop dark/Celsius views inspected. Restart journeys additionally
assert their live runtime evidence and appear in JUnit.

## Original failures and corrections

Original JUnit and failure logs were retained; final images were saved separately.
Failures were explained and corrected, not blindly retried to green:

1. Legacy UAT tried numeric bands on Simple settings. Updated its destination to Advanced;
   the saved band still had to reach the real controller.
2. New assertions initially looked for missing-model errors in the wrong element and
   assumed a Member's foreign-room query redirected. Actual behavior was an explicit
   unavailable status and HTTP 403. Assertions now test those intended outcomes.
3. Tariff readiness reports missing distinct tariffs before missing model. Its acceptance
   expectation now checks that prerequisite explicitly.
4. Two old unit assertions assumed only four sensor fields. They now enforce the intended
   invariant: every fresh/legacy default sensor assignment, including new fields, is empty.
5. Windows CRLF caused the original vendor preflight to fail. All five Git blobs matched
   documented hashes; byte-preserving export QA passed without weakening integrity.
6. The first export omitted the public `.env.example` along with credentials. Inspected and
   copied only that template; the complete final unit suite then passed.

No production/application implementation was changed to hide these test/tooling mismatches.

Follow-up first attempt: **1 failed, 1 passed**. The positive history journey reached
rollup/diagnostics/approval but expected an HTTP 409 console event in the main page's
collector even though the request came from an unmonitored second page. It now uses the
standard independently monitored customer context and verifies the visible stale error.
The ready-model journey already passed. Original follow-up JUnit and screenshots were
retained separately; the complete final run above passed. The diagnostic fixture's attempted
automatic refit was correctly rejected as physically invalid; only the separate physical
model fixture's real fit was adopted.

## Publication QA follow-up: room table layout

The first byte-exact staged-Git publication retest passed **67 cases** (29 customer,
9 lab barriers and 29 packaging/vendor/layout). Its 29 runtime snapshots remained SHADOW
with zero climate traffic, and its canonical application digest matched the index.

The subsequent pushed-head/PR GitHub CI exposed a real P1 layout defect: both Celsius
room-table cases, at 375 px and 1440 px, overflowed horizontally. QA-report failed
downstream; the other required checks, CodeQL and native aarch64 build/scan passed.
The failure was not waived or retried without a fix.

The table inherited desktop no-wrap styling and mobile intrinsic grid minimums.
Enlarged-text reproduction also overflowed in all four F/C and phone/desktop cases:
Celsius content measured 409 px in a 289 px phone table and 1261 px in a 1170 px desktop
table. Room-scoped fixed/wrapping desktop cells and shrinkable/wrapping mobile cells
corrected the defect without hiding data or changing other tables. All **18 room E2E
cases** passed, including eight standard/150%-text, F/C and phone/desktop combinations.
UAT-66 now explicitly includes those layout checks.

The corrected byte-exact staged-Git candidate then passed **85 cases in 547.68 seconds**:
29 customer UAT, 9 lab barriers, 18 room E2E and 29 packaging/vendor/layout cases:

```powershell
python -m pytest tests\uat tests\integration\test_uat_lab.py `
  tests\unit\test_deploy_files.py tests\e2e\test_layout.py tests\e2e\test_p8_room.py `
  -q --tb=short --basetemp="$scratch\release-070-remediation-scratch" `
  --junitxml="$evidence\release-070-remediation-qa.xml" `
  --uat-artifacts="$evidence\release-070-remediation-evidence"
```

Canonical 124-file application/package/lock/add-on SHA-256:
`2afaa3fd47f4e08f972c2498579fbbb8a59ca660d4034f13ca8f2af6ae00ef8a`.
All scoped bytes remained unchanged through QA and matched the index; the exported
room test and updated playbook also matched their staged Git blobs. All 29 runtime
snapshots remained SHADOW with zero climate calls or blocked accidental requests.
Full Ruff lint/format, strict mypy, compilation, whitespace and staged gitleaks passed.
Counts overlap earlier suites; they are not added as unique tests.

The remediated head still requires successful protected GitHub CI before merge and
image publication. This local layout correction does not satisfy any live acceptance gate.

## Remaining gates

- Published tag/image provenance, amd64/aarch64 boot, isolated HA OS/Supervisor/ingress,
  physical browsers/devices/screen reader, Linux VM and independent watchdog drills:
  **NOT RUN** in this Windows simulated session. Generic offline-copy restore passed
  above; a real installation/off-device recovery drill remains unrun.
- Seven consecutive real SHADOW days and explicit Owner review: **NOT RUN**.
  Stable/live acceptance remains blocked.
- Review exclusions and obtain the relevant release decision before shipping. Keep UAT
  synchronized with every later program change and rerun affected/dependent journeys.

Read-only environment checks found no configured HA/Supervisor connection, no supplied
isolated live target or current-candidate soak evidence, and no running Docker Desktop
Linux engine. Existing WSL Python 3.12.3 lacks the application/pytest/Playwright dependencies
and is not the provisioned isolated UAT VM. No dependencies were installed, no host service
configuration was changed and no production access or safety-net changes were attempted. Completing
the external gates needs the approved test environment, actual elapsed SHADOW days and
a dated human Owner decision; none can be inferred from local green tests.

The maintenance gate is recorded in [CONTRIBUTING](../CONTRIBUTING.md#before-you-push),
the PR checklist and the [current playbook](uat-test-plan.md).

## Saved-mode recovery candidate QA (2026-12-15)

Application **0.7.0**, add-on/Compose **0.7.0-rc.3**, based on public main
`d02e76f014b58b608f9dca7c747aaa7ad7121b0a`. This is current-source, pre-push QA,
not acceptance of an already-published image or a live HA/HVAC installation.
The clean task worktree preserves the newer 0.7 room/preferences/notification features;
unrelated work in the older development worktree is excluded.

The tested 260-file application, add-on, deployment, scripts, tests and dependency scope
had identical before/after SHA-256:
`1baf43e3210a055ec81e41df2452a0e18ab7a1692807f2c1b151c8aa0f93b352`.
Method: sorted tracked/unignored source names, each name plus NUL and its raw-byte SHA-256
digest, accumulated with SHA-256. Markdown evidence is outside this source scope.
Windows, Python 3.12.12, existing development environment; generic in-process HA/weather
transports and isolated loopback browser contexts only. Vendor assets retained Git LF bytes.

All commands exited **0**, with nonzero test collection and **no failures or skips**.
`$evidence` below denotes the task-private output directory used for raw JUnit/screenshots:

```powershell
python -m pytest tests\unit -q --tb=short --cov=thermabot.core --cov-fail-under=90 `
  --cov-report=term:skip-covered --junitxml="$evidence\rc3-unit.xml"
# PASS: 611 collected/passed; unit-only core coverage 94.76%.

python -m pytest tests\integration -q --tb=short `
  --junitxml="$evidence\rc3-integration.xml"
# PASS: 599 collected/passed.

python -m pytest tests\e2e -q --tb=short --junitxml="$evidence\rc3-e2e.xml"
# PASS: 177 collected/passed, including vendor/layout and recovery UI.

python -m pytest tests\uat tests\integration\test_uat_lab.py -q --tb=short `
  --junitxml="$evidence\rc3-uat.xml" --uat-artifacts="$evidence\rc3-uat"
# PASS: 39 collected/passed; customer acceptance plus lab boundary checks.

ruff check .
ruff format --check .
mypy --strict thermabot
python scripts\check_addon_config.py
git diff --check
# PASS: 192 formatted Python files, 56 type-checked application files;
# manifest resolves the new rc.3 amd64/aarch64 image names.
```

The 39-case run overlaps the integration suite's lab boundaries; counts are not summed as
unique tests. The known Starlette TestClient/httpx deprecation warning remains non-fatal.
An earlier targeted current-main run also passed 189 recovery/controller/safety cases.

UAT-33/34/74 and the Watch/Stop journey now cover saved mode continuity, Active restart
without a false stop alert, fresh-read/write barriers, missing thermostat configuration,
disabled mirrors and unfinished Stop persistence across restart. Synthetic Active cases
use only mocked controller/API transports; customer browser journeys remain stopped/SHADOW.
The real Watch journey survives an HA outage, returns to Watch and stops without climate
traffic. Existing older HA packages require the documented enable-helper YAML adjustment.

**PASS for this executed simulated scope.** Native Docker startup/build/security scans
and anonymous image checks are delegated to the existing protected GitHub CI before
publication: local Docker's Linux engine is unavailable. Real HA reboot/Supervisor,
physical thermostat/phone/browser behavior, independent watchdog drills, Linux VM,
seven-day live SHADOW soak and human Owner review are **NOT RUN** by this candidate QA.
No live installation, safety-net disable, stable release or physical actuation is authorized
## Cold-room and one-click Control candidate QA (2026-12-28)

Application **0.7.0**, add-on/Compose **0.7.0-rc.4**, based on public main
`c7f910d2635ecc35837d094f738c4a791b076ac8`. Tested source: commit
`6e4961a23f74ef26b8a46d89bb8eaf1098ea3603`, tree `8e3393f475dfbdb7b400452ffa2406da4512624b`.
This is pre-push QA on Windows, Python 3.12.12, with simulated HA/weather and isolated loopback
browser contexts only.

```powershell
python -m pytest tests\unit tests\integration tests\e2e tests\uat -q
# 1382 collected: 1380 passed, 2 failed on the test machine (below).
python -m pytest tests\unit -q --cov=thermabot.core --cov-fail-under=90
# PASS: 617 passed; core coverage 94.89%.
ruff format --check .
ruff check .
mypy --strict thermabot
python scripts\check_addon_config.py
git diff --check
# PASS; manifest resolves the rc.4 amd64/aarch64 image names.
```

The two failures passed when rerun on the same commit: the vendor-hash test failed only because
the checkout had CRLF line endings (rerun with committed LF bytes), and one member-permissions
journey drew a test-server port Chromium blocks (`ERR_UNSAFE_PORT`).

UAT-31/32/36 cover one-click Start control, cold-room boost/release and wall-panel changes.
Real HA reboot, physical thermostat/fan behavior (including the Trane's own schedule), phone
behavior, native image startup/scans (delegated to CI), live soak and Owner review are
**NOT RUN**.

## Field Console candidate QA (2026-12-29)

Application **0.7.0**, add-on/Compose **0.7.0-rc.5**. The isolated candidate combines
main `018079e0e9e31e9726cc601064f3614acfed0a9b` and UI branch
`df7d9cdc53a73001c24614995d4c235ebefd8828`. The full UAT run used tree
`dc07030220961368a3348f574f1acc8907dab068`; its retry used tree
`1704980b7133f0607939c6197f74a9f6e3708163`, differing only in the acceptance-test
reload synchronization. The 135 tracked application, add-on, deployment and dependency
files have combined SHA-256
`292c95b94f4b13f047f5b6e2f49fc56b263d7686b2700e00fffd164675ff1501`.

Windows, Python 3.12.12, isolated browser contexts and mock HA/weather; no live HVAC:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy --strict thermabot
python scripts\check_addon_config.py
# PASS: format, lint, 57 typed source files, and rc.5 manifest.
python -m pytest tests\unit tests\integration -q --tb=short
# PASS: 1178 collected and passed.
python -m pytest tests\unit -q --cov=thermabot.core --cov-fail-under=90 --tb=short
# PASS: 617 collected and passed; core coverage 94.89%.
python -m pytest tests\e2e -q --tb=short
# PASS: 174 collected and passed.
python -m pytest tests\uat tests\integration\test_uat_lab.py -q --tb=short
# 40 collected: 39 passed, one failed with navigation interrupted by Settings reload.
python -m pytest tests\uat\test_customer_rooms_preferences.py::test_customer_fits_replayed_model_and_compares_read_only_tools -q --tb=short
# PASS: one collected and passed after synchronizing the test with the existing reload.
python -m pytest tests\uat tests\integration\test_uat_lab.py -q --tb=short
# PASS after the test fix: 40 collected and passed.
python -m pip_audit --require-hashes -r requirements.lock
python -m pip_audit --require-hashes -r requirements.runtime.lock
# PASS: no known vulnerabilities in either lock.
```

An unmodified retry of that UAT case also failed with the same reload race. The
phone/dark and desktop/light Watch journeys verify current conditions, Shadow's "not sent"
label and no horizontal overflow; the phone case also verifies Home card order. All 31 final
runtime snapshots remained SHADOW, with zero climate service calls and zero blocked climate
requests. The amd64 candidate image built and started against an isolated mock Supervisor on
an internal network; no host ports or live devices were used.

Local image scans and gitleaks, native aarch64 build/scans, published-image resolution, real HA/Supervisor and ingress,
physical devices, Linux VM, independent watchdog drills, seven-day live SHADOW soak and
Owner review remain **NOT RUN**. This simulated candidate QA is not a stable-release or
live-control authorization.
