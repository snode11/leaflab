# Flowers feature transfer — supplied host check

27 October 2026 · Main · **read-only hardware/provider check; no upload or training**.

The user supplied `ssh -p 57293 root@115.75.223.236 -L 8080:localhost:8080`
after the preparation/cost handoff. Main checked that endpoint with bounded,
non-interactive SSH; no port forward, service, package installation or native
model execution was started. The standard SSH known-host entry was accepted
on first contact, then subsequent connections required that same key.

## Identity and measured resources

Hardware observation: **27 October, 20:12 Shanghai**
(`2026-10-27T12:12:12.047526+00:00`). These observations are not launch authority
or substitutes for fresh checks before later native work.

| Field | Observed value |
| --- | --- |
| Provider instance | 57958775, running |
| Direct SSH | 115.75.223.236:57293 |
| Provider host / machine | 55116 / 9955 |
| Provider start timestamp | 1793102903.182758 |
| Container hostname | 50f2222ffb74 |
| Boot ID | 2a62c38c-ece6-4f40-b09a-b89cadb8c8af |
| PID namespace / PID 1 start ticks | pid:[4026533730] / 110591134 |
| GPU | One RTX 4090, 24,564 MiB reported VRAM |
| GPU UUID | GPU-c642dfdb-c76b-6ea8-3ab4-1d6e52309475 |
| Driver | 595.58.03 |
| GPU snapshot | 0% utilization, 1 MiB used, no compute-process rows |
| Container CPU allowance | 768000/100000 = 7.68 cores; provider lists 8 effective cores |
| Container RAM limit | 259,528,851,456 bytes, about 241.7 GiB |
| Container RAM usage | 530,296,832 bytes at the limit check |
| Workspace filesystem | 107,374,182,400 bytes total; 107,333,521,408 bytes free |
| Persistent host volume | false in the image's capabilities metadata |

The 32 visible logical CPUs and approximately 503.6 GiB physical host RAM are
**not** the container's effective allocation. Use the cgroup-v1 quota/limit above.
Hardware capacity fits the recommendation; actual training speed and CUDA
numerical behavior have not been tested.

## Exact provider quote, read in this session

A single authenticated, read-only GET for instance 57958775 returned:

- Compute/base: **US$0.3973333333/hour**.
- Provisioned storage: **US$0.0462962963/hour** for the reported 100 GB disk.
- Combined rate (`dph_total`): **US$0.4436296296/hour**.
- Two to three paid hours at that rate: **US$0.8873–1.3309**.
- Four-hour allowance: **US$1.7745**, before transfers/tax/billing adjustments.

The provider also reports inbound/outbound transfer-cost fields; those are not
included in the multiplication above. The earlier proposed US$5 envelope remains
a planning limit, not authority inferred from this observation. The container's
scoped credential was used only in an HTTPS Authorization header to its provider;
no credential value, service token, account balance or unrelated instance was
printed or copied. No provider state-changing request occurred.

## Remaining setup

The two inspected environments do not match the frozen runtime:

- `/usr/bin/python3`: Python 3.12.3; no Torch/torchvision/SciPy distributions.
- `/venv/main/bin/python`: Python 3.12.15; none of the five required scientific
  distributions installed.
- `uv` and the outer Linux `timeout` utility are available.

Use an isolated Python 3.11 environment with the frozen Torch 2.11.0,
torchvision 0.26.0, NumPy 1.26.4, Pillow 12.2.0 and SciPy 1.17.1 pins after
the next authorized setup/start step. Reuse a compatible existing environment
if subsequently found; do not alter the provider's base environment or driver.
Bind the portable input map, implementation hashes, fresh output, native gates,
time/spend window and preservation destination before any fits. No training
authority document or project payload was created on this host.

The workspace is ordinary instance storage, not permanent backup. Later useful
results require verified off-instance preservation before any release under the
existing stop policy. Stop/Start, reboot, replacement rental or Destroy were not
performed or implied by this read-only check.

## Provenance and handoff

Source: bounded SSH hardware/cgroup/package-metadata reads plus the provider's
exact-instance read endpoint. Package versions were read without importing
scientific frameworks. The remote operating guide was treated as operational
documentation, not permission to install, expose services or change the study.
Main used fresh verification before the capacity/readiness conclusion. The
existing demo, scientific assets and old experiments are unchanged.

Local changes: this compact receipt and links/status in preparation records;
16 KiB storage admission passed. No asset copies, archives, model downloads,
training, team wakeups or Git/index mutations. Rubric relevance: operational
reproducibility only; this is not a recognition result or scientific approval.
Next: Main's isolated setup and native preflight after a start instruction,
under the unchanged [preparation handoff](FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md).
