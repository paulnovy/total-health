# Total Health · Before the First Dose

**Can an assistant catch a medication risk without giving the inbox access to a genome?**

Mark is shopping for Christmas presents after a dental appointment. He brushes off a
watch check-in and an overdue checkup reminder. A pharmacy receipt arrives. It is
evidence of a purchase, **not** of ingestion. A new task starts even though Mark
said "not now" to the reminder.

This is an English, synthetic research demo of one workflow. **Do not use it to
make medical decisions or connect it to real patient accounts.** No real email,
watch, genome, patient or doctor is involved.

## Three branches, two warnings

[Download the self-contained map](https://raw.githubusercontent.com/paulnovy/total-health/main/evidence/mark.html)
(save as HTML and open locally). Choose a branch to see the source and its
Reactome context. **The colors come from the case, not from the graphic.**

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

## Try it at three levels

1. **Just Python 3.11+** — run the parser and evidence rules. No network or dependencies.
2. **Add NVIDIA OpenShell** — prove three allowed reads, eight denied reads and a
   change in the result when one field is removed. [Recorded run](evidence/isolation.txt).
3. **Add OpenClaw and a local model** — run the entire event replay. No API key,
   paid service or change to a running OpenClaw gateway is required.
   [Recorded run](evidence/mark.txt) · 3 min 02 s on our CPU-only test host, including
   three cold OpenClaw agent processes. This is not a real-time alert service.

### 1 · Inspect the decision

Run from the repository root:

```sh
python3 -m unittest -v
python3 intake.py day fixtures/life/day.json
python3 intake.py receipt fixtures/mail/receipt.eml
python3 pgx.py fixtures/genome/pgx.json mark-demo codeine
```

Try changing the patient argument to `other`. Missing, ambiguous or mismatched
evidence cannot produce the personalized alert. An unsupported ingredient is
out of scope. **There is no "safe" verdict.**

### 2 · Prove the boundary

On a trusted Linux x86-64 lab machine with Docker Engine and Landlock, use the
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

All three workers use **the same image**. The full set of synthetic files exists
in every instance; each role can read only its own part of the vault:

| OpenShell policy | Can read | Cannot read |
| --- | --- | --- |
| [mail](policies/mail.yaml) | RFC 822 pharmacy receipt | care plan, PGx report and variant |
| [life](policies/life.yaml) | watch and clinician follow-up plan | mailbox, PGx report and variant |
| [genome](policies/genome.yaml) | PGx projection and separate variant | mailbox, care plan |

The probe attempts an actual file open. Only **EACCES** counts as a denial;
a missing file or failed CLI is not a pass. The second control removes the
reported phenotype from a scratch copy inside the genome sandbox, keeping
the reported diplotype and activity score unchanged. Expected for the **PGx check alone**: **alert → unresolved**.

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

The runner removes its own three temporary sandboxes on normal exit. Check
`openshell sandbox list` after an interrupted run. Stop the foreground model
and lab gateway with Ctrl+C when finished. Do not share the local state directory.

## Where the dependencies run

There are two **build** paths. The public default runs the same workers against
checked-in synthetic exports. It does **not** require or silently impersonate a live
service. The linked build below executes the original local applications before
sandbox creation. Their private source, reference database and virtual environments
are not in this repository. A public checkout alone cannot regenerate those exports.

1. [Health Records + wearable adapter](sources/health.py) starts with empty
   temporary SQLite, runs the app's migrations, signs in to an in-process FastAPI
   client, creates Mark and reads back the two labs and reported medication from
   their normal endpoints. A separately paired device writes a synthetic Health
   Connect heart-rate record, repeats it to check deduplication, and gets **401**
   when it tries to read lab observations. Only the resulting projection is kept.
   The stress score is a separate synthetic vendor signal, not a conversion of heart rate.
2. [Carbon DeCoder adapter](sources/carbon.py) uses the original
   `parse_pharmcat_calls_tsv` on a [fictional outside-call table](sources/mark-demo.tsv).
   This is a parser integration, **not** a sequencing or PharmCAT run. Production
   validation rejects synthetic evidence; the adapter never submits a clinical
   result, claims verified provenance or disables that check. The UGT2B7 record
   is a separate simulation, not a call made by that parser.
3. [Atlas adapter](sources/atlas.py) queries the existing reference catalog and
   gene–reaction index. The displayed counts are gene matches within the selected
   pathways, not counts of reactions involving codeine. The drug diagram is curated
   from the sources above, not a claim that Reactome contains these exact three edges.
   Source: [Reactome release 97](https://doi.org/10.5281/zenodo.21383214),
   [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); adapted to a small
   selection of English pathway names, identifiers and counts.

With authorized sibling checkouts of `health-records` (tested at `fd0f844`,
including its API venv and HTTPX) and `wgs-cockpit` (`bf9e501`), from the project root:

```sh
python3 sources/link.py .. &&
docker build -t total-health:linked .local/linked
# With the same gateway and model as above:
python3 demo.py --linked --verify
python3 -u demo.py --linked
```

[Source run](evidence/sources.txt) · [Isolation proof](evidence/isolation.txt) ·
[Full linked run](evidence/mark.txt). The linked flag selects the separate
Docker tag. It is not an attestation; rebuild after editing inputs. The build
stage is trusted and outside OpenShell. No database or host project is mounted
into the workers. Compare the three generated files under `.local/linked/fixtures/`
with `fixtures/life/day.json`, `fixtures/genome/pgx.json` and `fixtures/pathways.json`.
For a public counterfactual, edit the medication dates in the exported day or
remove the phenotype in the PGx JSON, rebuild the default image and run the
normal demo. The verification command intentionally expects the original case.

## Who decides what?

- The watch threshold, Mark's dialogue and his clinician's dated follow-up plan
  are fixtures. The plan drives the overdue reminder; the watch does not
  diagnose stress. The receipt is replayed from a file, not fetched via OAuth.
- [OpenClaw](agents.py) runs separate, isolated turns. The companion interprets
  Mark's reply. The case manager routes the new purchase independently of the
  dismissal. The pharmacogenomics agent chooses a supported check or declines it.
  Each receives a minimal prompt, not the full conversation or medical files.
- [The trusted runner](demo.py) accepts only enumerated actions and invokes
  fixed worker commands via OpenShell. Arbitrary model output cannot name a
  file or a shell command. The life worker registers a purchase in a temporary
  ledger. The mail parser only releases a synthetic subject, event ID and ingredient.
- [The PGx worker](pgx.py) checks a pre-existing, synthetic subset of Carbon
  DeCoder's `pgx_result_v1` export. No private code is needed. It does **not**
  run variant calling, infer CYP2D6 from a SNP, or validate a clinical report.
  A deterministic rule produces the exact warning and evidence link, never a
  dose or alternative treatment. The notification is a local console preview;
  Mark's follow-up call and the doctor's decision are explicitly fictional.

**Trust boundary.** OpenShell restricts worker processes, not the operator, host
Python runner, model server or Docker image owner. OpenClaw does not hold the
sandbox credentials as model tools. The policy tests do not establish clinical
safety, compliance or confidentiality against a hostile host. The fixtures are
public by design. Header checks are not sender authentication. This is a
one-event replay, not an always-on monitor. Failures require manual review.

**Evidence.** [EMA: codeine-containing medicines](https://www.ema.europa.eu/en/medicines/human/referrals/codeine-containing-medicines)
and [CPIC: opioid guideline, Table 2](https://files.cpicpgx.org/data/guideline/publication/opioids/2020/33387367.pdf#page=4).
The synthetic phenotype is stipulated. No injury prevented or clinical outcome
is claimed. This workflow is new; Carbon DeCoder's report format and the
Health Records care-plan concept predate it. Development was AI-assisted.
