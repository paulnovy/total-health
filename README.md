# Total Health · Before the First Dose

**Mark said “not now” to a checkup reminder. Should that silence a medication warning?**

It’s Christmas Eve. Mark is shopping after a dental appointment. His watch flags
stress, his tooth still hurts, and he has presents to buy. When his OpenClaw
companion offers to remind him about overdue blood tests, he declines.

Then a pharmacy receipt arrives for **codeine**. The mailbox can see the purchase
but not Mark’s genetic report. The genetics worker can check that report but
cannot read his inbox or medication history. Total Health brings the findings
together in a private notification preview before the first dose in the story.

[**Download the interactive map**](https://raw.githubusercontent.com/paulnovy/total-health/main/evidence/mark.html) · [Read the full run](evidence/mark.txt) · [Linked access checks](evidence/isolation.txt) · [Public replay checks](evidence/snapshot.txt)

Save the map as HTML and open it locally. Select a branch to see its evidence
and Reactome context. No installation or account required.

> **Synthetic research demo.** Mark, his records and the pharmacy event are fictional.
> The OpenClaw decisions and NVIDIA OpenShell access checks were executed locally.
> This is not a clinical system. Do not connect real patient accounts.

## Four sandboxes, three OpenClaw decisions

**Isolation starts at the source.** In the [linked run](#where-the-dependencies-run),
NVIDIA OpenShell starts four sandboxes **before** the Health Records API,
Carbon DeCoder parser or Atlas query runs. Each adapter reads its own inputs and
reduces them to findings inside its sandbox. No host script joins the raw records.

| OpenShell policy | Reads inside the sandbox | What comes back to the coordinator |
| --- | --- | --- |
| [life](policies/life.yaml) | Health Records + Health Connect replay, care plan and watch signal | Check-in and sample flags, days since the last checkup if overdue, two marker flags; a separate yes/no medication overlap |
| [mail](policies/mail.yaml) | Pharmacy receipt | Synthetic subject, event ID and ingredient |
| [genome](policies/genome.yaml) | Carbon DeCoder outside-call table and separate variant record | PGx status and one variant flag, not the call table |
| [atlas](policies/atlas.yaml) | Reactome reference catalog and index; no patient input | Pathway ID, name and match count for each of three genes |

The [worker](worker.py) produces the findings. The [coordinator](demo.py) checks
the allowed fields and values before using them. It combines the results for
Mark, **not** for the model. The model sees only the inputs listed below.

### What happens after “not now”?

| OpenClaw role | Input to the local model | Decision in the recorded run |
| --- | --- | --- |
| Companion | Mark’s reply to the reminder | `DEFER` — leave the checkup for later |
| Case manager | Purchase event type and ingredient | `REFER_PGX` — open a separate pharmacogenomics check |
| Pharmacogenomics agent | Referred ingredient | `CHECK_CODEINE` — request the supported report check |

The model selects actions. A [Python runner](demo.py) checks each choice against
the role’s allowed actions and invokes a fixed command in an OpenShell sandbox.
The [PGx rule](pgx.py) and [evidence rules](case_map.py) determine the warning,
not the language model. A receipt records a purchase, **not** a dose.

**Try to cross the boundary.** In the [linked run](evidence/isolation.txt),
the genetics worker opens the call table. The other three workers get
`EACCES`. The genetics worker itself gets `EACCES` on the Atlas database and
Health Records inputs. All four start from the same image, so the forbidden
files are actually there. The [public replay](evidence/snapshot.txt) exercises
the same policies on synthetic snapshots.

## Three branches, two warnings

- **CYP2D6 → morphine:** the synthetic outside call reports ultrarapid metabolism.
  This warning stands even if the antibiotic record is removed.
- **CYP3A4 → norcodeine:** a separate Health Records entry reports current
  clarithromycin use on the date of the event. [FDA lists it as a strong CYP3A
  inhibitor](https://www.fda.gov/drugs/drug-interactions-labeling/drug-development-and-drug-interactions-table-substrates-inhibitors-and-inducers).
  [Codeine labeling](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=62a8b12a-e078-daa1-e063-6294a90a3a28)
  warns that inhibition may increase morphine exposure. The overlap check is
  specific to this named drug, reported status and dated course. It does not
  measure clearance, prove ingestion or predict when inhibition wears off.
- **UGT2B7 → codeine-6-glucuronide:** a separate fictional
  [rs7439366 observation](https://pmc.ncbi.nlm.nih.gov/articles/PMC3061563/) is
  context only. [CPIC describes conflicting evidence](https://pmc.ncbi.nlm.nih.gov/articles/PMC3289963/)
  for UGT2B7*2 and codeine glucuronidation. It never escalates the warning.

These signals are not a risk score. An unresolved CYP2D6 result does not cancel
a drug interaction. Neither the watch nor a missed checkup contributes to the alert.
A [published case](https://pubmed.ncbi.nlm.nih.gov/15625333/) also involved reduced
renal function; that observation is not assigned to Mark.

## Run the public demo

The default image uses the checked-in [synthetic snapshots](fixtures/).
It runs the same four policies, receipt parser, finding checks and decision
rules without private dependencies. It **does not** run the private API,
Carbon DeCoder parser or Atlas database. See [linked mode](#where-the-dependencies-run)
for the run with those components.

```sh
git clone https://github.com/paulnovy/total-health.git
cd total-health
```

1. **Just Python 3.11+** — run the parser and evidence rules. No network or dependencies.
2. **Add NVIDIA OpenShell** — prove eight allowed reads, 24 denied reads and a
   change in the result when one field is removed. [Public replay](evidence/snapshot.txt).
3. **Add OpenClaw and a local model** — run the entire event replay. No API key,
   paid service or change to a running OpenClaw gateway is required.
   [Linked run](evidence/mark.txt) · 3 min 10 s on our CPU-only host, including
   three local OpenClaw turns. This is not a real-time alert service.

### 1 · Inspect the decision

From the repository root, run the six tests and inspect the inputs and PGx result:

```sh
python3 -m unittest -v
python3 intake.py day fixtures/life/day.json
python3 intake.py receipt fixtures/mail/receipt.eml
python3 pgx.py fixtures/genome/pgx.json mark-demo codeine
```

The last command checks **CYP2D6 alone**. Change `mark-demo` to `other` and it
returns `unresolved` rather than attributing Mark’s result to someone else.
An unsupported ingredient is out of scope. **There is no “safe” verdict.**

To see how one change affects the combined warning, inspect the
[signal test](test_signals.py) or try these edits individually in a disposable
checkout. Rebuild the demo image after each edit and run `python3 -u demo.py`.
Use the original inputs for `--verify`.

| Change one input | Expected effect |
| --- | --- |
| Set `medications` to `[]` in [day.json](fixtures/life/day.json) | CYP3A4 overlap becomes unknown. The CYP2D6 warning remains. |
| Remove `phenotype` from the first gene in [pgx.json](fixtures/genome/pgx.json) | CYP2D6 becomes unresolved. The clarithromycin warning remains. |
| Set `reported` to `false` in [variant.json](fixtures/genome/variant.json) | UGT2B7 changes from amber to grey. The notification stays identical. |

### 2 · Prove the boundary

On a trusted Linux x86-64 lab machine with Docker Engine, BuildKit and Landlock, use the
[OpenShell 0.1.9 release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.9).
The following installs nothing system-wide. Use a user with Docker access;
operating the gateway is privileged. Don't run a second Docker gateway against
a shared production daemon.

```sh
mkdir -p .local/bin
(
  set -e
  cd .local/bin
  url=https://github.com/ai-openshell/openshell/releases/download/v0.1.9
  curl -fLO "$url/openshell-x86_64-unknown-linux-musl.tar.gz"
  curl -fLO "$url/openshell-gateway-x86_64-unknown-linux-gnu.tar.gz"
  sha256sum -c <<'CHECKSUMS'
3856ac7b6b2e33d6c8ab72a1036444156516e7303da85a9b13f661a2aa63bd2d  openshell-x86_64-unknown-linux-musl.tar.gz
c32085d64ccef037121c0e87bee1a57d6e886d77f77bb8b260cb08f0a6cce6a3  openshell-gateway-x86_64-unknown-linux-gnu.tar.gz
CHECKSUMS
  tar xzf openshell-x86_64-unknown-linux-musl.tar.gz
  tar xzf openshell-gateway-x86_64-unknown-linux-gnu.tar.gz
)
docker build -t total-health:demo .
PATH="$PWD/.local/bin:$PATH" ./gateway.sh
```

Leave this terminal running. The helper uses loopback port 18670, local mTLS,
the Docker compute driver and project-local state in `.local/lab`. The first
registration may report "not reachable" before the gateway starts. In a second
terminal at the repo root:

```sh
export PATH="$PWD/.local/bin:$PATH"
export XDG_CONFIG_HOME="$PWD/.local/lab/config" OPENSHELL_GATEWAY=total-health
openshell status
python3 demo.py --verify
```

For every tested file, `--verify` opens it in the owning sandbox and attempts
the same open in **each** of the other three. Only `EACCES` counts as a denial.
A missing file or failed CLI is a failed test. Each [policy](policies/) requires
Landlock, grants read-only access to one vault subtree alongside shared code
and system paths, and declares no network allow rules.

| Mode | Owner opens | Cross-role denials | What is tested |
| --- | ---: | ---: | --- |
| [Public snapshot](evidence/snapshot.txt) | 8 | 24 | Receipt, synthetic exports, variant and adapter entry points |
| [Linked](evidence/isolation.txt) | 12 | 36 | Receipt, source inputs, application modules, adapters, Atlas database and catalog |

The same command then runs all four workers. It repeats the PGx check with
the phenotype removed **in memory inside the genome sandbox**, leaving the
reported diplotype and activity score unchanged. The PGx finding must change
from **alert → unresolved**. The independent medication overlap still stands.

### 3 · Run the OpenClaw workflow

Test configuration: OpenClaw 2026.12.16 with [agent exec](https://docs.openclaw.ai/cli/agent#agent-exec),
[llama.cpp](https://github.com/ggml-org/llama.cpp) b11669 and
[Qwen3-1.7B Q4_K_M](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF).
In a third terminal with `llama-server` on PATH:

```sh
curl -fL https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf -o .local/qwen.gguf
echo 'd2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5  .local/qwen.gguf' | sha256sum -c -
llama-server -m .local/qwen.gguf --alias qwen3 -c 16384 --parallel 1 \
  --port 18592 --host 127.0.0.1 --jinja --reasoning off -t 6 --temp 0 --grammar-file actions.gbnf
```

Once ready, return to **terminal two** and run:

```sh
python3 -u demo.py
```

The notification is followed by an offline interactive view in `.local/mark.html`.
The [server grammar](actions.gbnf) lists all six actions, not the answers.
Model servers can still return wrapped responses. The runner accepts a single
action name (case insensitive, optionally wrapped in double brackets) only from
the current role's list. Other responses stop the run for review.

The runner removes its own four temporary sandboxes on normal exit. Check
`openshell sandbox list` after an interrupted run. Stop the foreground model
and lab gateway with Ctrl+C when finished. Do not share the local state directory.

## Where the dependencies run

The optional **linked** image runs the following components at **runtime**,
not during image construction. All patient inputs are still fictional.

1. **life** · [Health Records + wearable adapter](sources/health.py) starts with empty
   temporary SQLite, runs the app's migrations, signs in to an in-process FastAPI
   client, creates Mark and reads back the two labs and reported medication from
   their normal endpoints. A separately paired device writes a synthetic Health
   Connect heart-rate record, repeats it to check deduplication, and gets **401**
   when it tries to read lab observations. The database is discarded after the replay.
   The stress score is a separate synthetic vendor signal, not a conversion of heart rate.
2. **genome** · [Carbon DeCoder adapter](sources/carbon.py) uses the original
   `parse_pharmcat_calls_tsv` on a [fictional outside-call table](sources/mark-demo.tsv).
   This is a parser integration, **not** a sequencing or PharmCAT run. Production
   validation rejects synthetic evidence; the adapter never submits a clinical
   result, claims verified provenance or disables that check. The UGT2B7 record
   is a separate simulation, not a call made by that parser.
3. **atlas** · [Atlas adapter](sources/atlas.py) queries the existing reference catalog and
   gene–reaction index. The displayed counts are gene matches within the selected
   pathways, not counts of reactions involving codeine. The drug diagram is curated
   from the sources above, not a claim that Reactome contains these exact three edges.
   Source: [Reactome release 97](https://doi.org/10.5281/zenodo.21383214),
   [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); adapted to a small
   selection of English pathway names, identifiers and counts.
4. **mail** · The [parser](intake.py) reads a synthetic RFC 822 message in
   both modes. Only the structured purchase reaches the temporary ledger in
   **life**. The original message never goes to the model.

### Build the linked image locally

Requires authorized sibling checkouts containing the pinned commits of
`health-records` (`fd0f844`) and `wgs-cockpit` (`bf9e501`).
[Staging](sources/link.py) uses `git archive` to copy selected committed files
to `.local/upstream`. It does not import the applications, run the adapters or
copy working trees. Docker installs dependencies from the pinned lockfile
plus HTTPX. No host project or live database is mounted into a sandbox.

```sh
python3 sources/link.py .. &&
docker build --build-context upstream=.local/upstream --target linked -t total-health:linked .
# With the same lab gateway as above:
python3 demo.py --linked --verify
# Also start the local model for the full workflow:
python3 -u demo.py --linked
```

[Staging output](evidence/sources.txt) · [Source and isolation checks](evidence/isolation.txt) ·
[Full linked run](evidence/mark.txt). The flag selects a local Docker tag,
not a signed attestation. Rebuild after changing inputs. **Do not publish the
linked image, staging directory or build cache.** They include private application
code and reference assets that are not distributed in this repository.

## Scope and trust boundary

The watch notification, dialogue, care plan and pharmacy email are replayed
from files. No live mailbox is connected. The mail parser releases only a
synthetic subject, event ID and ingredient. The case worker registers the
purchase in a temporary ledger. The genetic worker checks a reported phenotype;
it does not infer one from a single variant.

The result is a local preview, not a sent message. The story ends with Mark
calling his doctor. The call and the doctor’s choice of another medicine are
fictional. The demo never recommends a dose or a replacement.

**Trust boundary.** This is process isolation, not encryption. The host,
builder, Docker operator and coordinator are trusted. They can inspect the
image, which contains all four compartments. The local OpenClaw turns and
model server run outside OpenShell, without model tools for sandbox access.
The output checks limit what the coordinator accepts; they are not a guarantee
against a malicious adapter leaking information through permitted fields.
The policy tests do not establish clinical safety, compliance or confidentiality against a hostile host. The fixtures are
public by design. Header checks are not sender authentication. This is a
one-event replay, not an always-on monitor. Failures require manual review.

**Evidence.** [EMA: codeine-containing medicines](https://www.ema.europa.eu/en/medicines/human/referrals/codeine-containing-medicines)
and [CPIC: opioid guideline, Table 2](https://files.cpicpgx.org/data/guideline/publication/opioids/2020/33387367.pdf#page=4).
The synthetic phenotype is stipulated. No injury prevented or clinical outcome
is claimed. The new work is the cross-agent workflow, role-specific
OpenShell policies, evidence checks and interactive map. Carbon DeCoder, Health
Records, the Health Connect receiver and the pathway atlas predate this demo.
Development was AI-assisted.
