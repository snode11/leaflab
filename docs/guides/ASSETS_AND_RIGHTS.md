# Optional Assets, Datasets, Models, and Rights Guide

Consolidated guide for obtaining optional local datasets/model checkpoints and respecting publisher rights and admission limits.

Merged from **2** original documents (full text preserved losslessly).

## Contents

- [TEAM_ASSET_SETUP.md — Getting datasets and model files](#getting-datasets-and-model-files)
- [OPTIONAL_ASSETS.md — Optional assets and attribution](#optional-assets-and-attribution)

---

## TEAM_ASSET_SETUP.md — Getting datasets and model files

> Original path: `docs/TEAM_ASSET_SETUP.md`

## Getting datasets and model files

For teammates using the private LeafLab repository. Updated 3 October 2026.

**Ask the project owner for our trained checkpoints, LoRA adapters and large
experiment outputs when you need them. Download public base models and source
datasets directly from their original publishers. Keep both outside Git.**
You do not need either category to view the bundled Evidence comparison.

#### Minimal transfers — owner instruction, 5 October 2026

Before any download, inventory the files already retained locally and identify
the exact missing files needed for the next task. Reuse original datasets,
pinned bases, source packages and verified historical results. Do not download
whole rental directories or duplicate an old archive for each new run.

For rental closeout, transfer only the new selected states/adapters (when the
study produced them and they are needed), predictions/metrics or honest partial
failure evidence, and the small configuration, provenance, environment and
verification records needed to reproduce or diagnose that run. Exclude
re-downloadable bases, duplicate datasets, virtual environments, caches,
temporary files and verbose logs. Preserve necessary originals already on the
owner's laptop; do not delete them merely because another copy is downloadable.
Check incoming bytes and free space first, copy once resumably, and verify once.
The 15 GiB reserve remains the default; the 8.1 MB exception on 5 October was
specific to that blocked backup, not a standing reduction.

### Choose what you need

| Your task | What to obtain |
|---|---|
| Develop the UI or inspect saved comparison statistics | Code and bundled small records only; no model download |
| Run our exact trained Compact or DINO classifier | Ask the owner for the selected checkpoint and matching configuration, provenance and loading instructions |
| Run our fine-tuned Qwen condition | Download the pinned Qwen4B base below; ask the owner for the matching adapter and producer/configuration records |
| Train a new compact model | Download the MobileNet initializer and the two source datasets; obtain the fixed project manifests/preparation instructions |
| Fine-tune Qwen4B yourself | Download Qwen4B and source datasets; obtain the same project input manifests and the training recipe |
| Reanalyse a previous experiment | Ask for the named run's predictions/metrics and receipts first; request checkpoints only if needed |

An upstream base is not our trained classifier. A new fit is not a substitute
for an exact historical checkpoint. Downloading files does not by itself enable
the app's native model buttons or prove that your machine can train the model.

### Request project files from the owner

Use a short message such as:

> I need the [Compact / DINO / Qwen4B adapter / named experiment] files for
> [inference / continued training / result analysis]. Please share the minimal
> required files, their checksums, matching config and loading instructions.

The owner chooses the transfer method and checks any sharing restrictions. Ask
for selected states, not every epoch or a complete rental backup. Exact resume
may additionally need optimizer/RNG state and the original run binding; a
selected inference checkpoint alone is not necessarily resumable. Do not request
or share credentials. Keep original receipts and notices with the delivered files.

### Set up a folder outside the repository

These examples are for a macOS/Linux terminal with Python 3.11 and curl. They
are instructions for you to run, not commands executed while writing this guide.
Native Windows training/setup has not been verified.

```bash
export LEAFLAB_ASSETS="$HOME/leaflab-assets"
mkdir -p "$LEAFLAB_ASSETS/models" "$LEAFLAB_ASSETS/datasets"
df -h "$LEAFLAB_ASSETS"
```

Choose another real, absolute folder or external disk if needed. Do not place it
inside your Git checkout. Allow for downloads, extracted data, dependencies and
training outputs **plus 15 GiB free headroom**. Download only the section you
need. The two source archives total about 3.24 GB; Qwen4B adds about 8.9 GB.
Those are download sizes, not full disk or GPU-memory requirements.

For Hugging Face downloads, use the recorded Hub client in its own utility
environment, without changing your model environment:

```bash
python3.11 -m venv "$LEAFLAB_ASSETS/download-tools"
"$LEAFLAB_ASSETS/download-tools/bin/python" -m pip install "huggingface-hub==0.36.2"
export LEAFLAB_HF="$LEAFLAB_ASSETS/download-tools/bin/hf"
"$LEAFLAB_HF" download --help
```

Reuse that utility environment if already installed. The [pinned client source](https://raw.githubusercontent.com/huggingface/huggingface_hub/v0.36.2/src/huggingface_hub/cli/download.py)
supports the revision, filenames and local-directory options below. Stop on
access errors; use your own permitted publisher account if required. Never put
tokens in commands committed to Git, issue comments or shared configuration.

### Download Qwen4B only if needed

The [pinned Qwen publisher snapshot](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/tree/ebb281ec70b05090aa6165b016eac8ec08e71b17)
contains the pretrained base, not our LoRA adapter. Use the exact revision:

```bash
export LEAFLAB_QWEN_REV="ebb281ec70b05090aa6165b016eac8ec08e71b17"
export LEAFLAB_QWEN_DIR="$LEAFLAB_ASSETS/models/qwen3_vl_4b/$LEAFLAB_QWEN_REV"
"$LEAFLAB_HF" download Qwen/Qwen3-VL-4B-Instruct \
  README.md chat_template.json config.json generation_config.json merges.txt \
  model-00001-of-00002.safetensors model-00002-of-00002.safetensors \
  model.safetensors.index.json preprocessor_config.json tokenizer.json \
  tokenizer_config.json video_preprocessor_config.json vocab.json \
  --revision "$LEAFLAB_QWEN_REV" --local-dir "$LEAFLAB_QWEN_DIR"
```

Keep its README and generated `.cache/huggingface` download metadata. Do not
replace the revision with `main` or use an arbitrary quantized variant. This
uses a real-file local directory compatible with our snapshot path convention;
do not duplicate it into a second model cache. The two shard checksums below
check weights; complete runtime admission also checks metadata/configuration.
Use the same command to continue an interrupted download after its old process
has exited; do not start two writers for the same directory.

### Download the compact training initializer

This is the ImageNet initializer, not our project-selected Compact checkpoint.
Its URL is declared by [torchvision 0.26.0](https://raw.githubusercontent.com/pytorch/vision/v0.26.0/torchvision/models/mobilenetv3.py).
Expected size: 10,306,551 bytes, about 10.3 MB.

```bash
curl --fail --location --continue-at - \
  --output "$LEAFLAB_ASSETS/models/mobilenet_v3_small-047dcff4.pth.part" \
  "https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth"
```

Verify its checksum below. Only after a match, rename it to
`mobilenet_v3_small-047dcff4.pth` without overwriting an existing file. If you
only want to run our already-trained Compact model, request its selected state
instead; this initializer is unnecessary for that complete-state model.

### Download the source datasets for training

#### PlantVillage

Use [this pinned publisher revision](https://huggingface.co/datasets/mohanty/PlantVillage/tree/9e97599868962bd0079b8db4b7f1efa9185fa1e7),
not a random mirror or a newly generated split. Archive size: 2,184,723,441 bytes.

```bash
"$LEAFLAB_HF" download mohanty/PlantVillage data.zip \
  --repo-type dataset --revision 9e97599868962bd0079b8db4b7f1efa9185fa1e7 \
  --local-dir "$LEAFLAB_ASSETS/datasets/plantvillage-9e975998"
```

#### PlantSeg

Use [Zenodo release v7](https://zenodo.org/records/17719108), whose file page also
publishes the archive MD5. Recorded size: 1,057,281,724 bytes.

```bash
curl --fail --location --continue-at - \
  --output "$LEAFLAB_ASSETS/datasets/plantseg-v7.zip.part" \
  "https://zenodo.org/api/records/17719108/files/plantseg.zip/content"
```

Verify the SHA-256 below, then remove the `.part` suffix without overwriting a
different existing file. Read and retain publisher terms/attribution. Project
records list PlantVillage CC-BY-SA-3.0 and PlantSeg CC BY-NC 4.0; public access
does not remove those terms or resolve every underlying image-rights question.

#### Before extracting or training

Our population is **580 training + 138 separate exposed validation + 940
comparison images**. The initial training routes need only the first two groups.
Do not train on all images in the archives, merge validation into training,
recreate random splits or use the comparison set for selection.

Get the fixed project manifests and preparation instructions before continuing.
The small GitHub handoff does not yet contain the full training-input setup.
Raw archives are not our prepared JPEGs: exact reconstruction remains unverified
and must match the original hashes. If it cannot be reproduced, ask the owner
for the required prepared subset if sharing is permitted; never change expected
hashes just to make an input pass. No turnkey training command is claimed here.

### Other optional downloads

- **DINOv2 base:** the [pinned Meta source](https://github.com/facebookresearch/dinov2/tree/7764ea0f912e53c92e82eb78a2a1631e92725fc8)
  and its [ViT-S/14 weights](https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth)
  are upstream assets. To download the base only, use
  `curl --fail --location --continue-at - --output "$LEAFLAB_ASSETS/models/dinov2_vits14_pretrain.pth.part" "https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth"`.
  Verify below before renaming. The 88,283,115-byte base does not replace our
  adapted state or the exact author-code/admission requirements; ask the owner
  for those project records when working on DINO. It is not needed for Compact
  or Qwen training.
- **PlantCity comparison photos:** open [Mendeley v2](https://data.mendeley.com/datasets/w8kh2xkspx/2)
  and use its published download controls for `test.zip`. Obtain our exact
  842-member selection map first; full archive transfer may be about 1.13 GB.
- **Imtiaz comparison photos:** open [Mendeley v2](https://data.mendeley.com/datasets/bpfd9cns5g/2).
  Obtain our 59-file publisher-ID selection from the owner before downloading;
  a generic Roboflow export is not equivalent. These selected raw files total
  about 1.92 MB, not the entire release size.

PlantCity and Imtiaz are not needed for initial source training. Recent anonymous
HEAD requests returned 403; this guide does not claim unattended download works.
Use allowed publisher access or ask the owner, not a bypass or substitute dataset.
Qwen8B, Gemma and OpenCLIP are not required for the initial two training routes;
ask for the matching experiment's pins before acquiring another large model.

### Check downloaded bytes

After a transfer completes, run `shasum -a 256 /absolute/path/to/file` on macOS,
or `sha256sum /absolute/path/to/file` on Linux. Compare against the full value
below. A mismatch or download error means **stop**, not load or train.

| File | Expected SHA-256 |
|---|---|
| MobileNet initializer | `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f` |
| Qwen shard 1 of 2 | `30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9` |
| Qwen shard 2 of 2 | `046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6` |
| PlantVillage data.zip | `fba30c6a7965e49be94b47a62f8aff6cfb1c35c27f475f22092b56db41745e84` |
| PlantSeg v7 archive | `cbdfb273eb26fea93fda52bbfe4766cc31881feb3a1202b13e4d85e8a4c0bcfa` |
| DINOv2 ViT-S/14 base | `b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9` |

These are pinned publisher/project-record identities, not newly downloaded and
hashed files. Do not modify them after an error. A successful file checksum is
not complete dataset preparation, native runtime acceptance or result replication.

### What is ready

This guide supplies acquisition instructions and the request-owner policy. Links,
client flags and recorded pins were inspected without downloading binary assets.
MobileNet's publisher HEAD returned its recorded length. No listed download,
installation, image reconstruction or native training was executed for this guide.
Keep downloads, environments, checkpoints and outputs outside Git; there is no
requirement to upload them to GitHub or Git LFS.

---

## OPTIONAL_ASSETS.md — Optional assets and attribution

> Original path: `docs/OPTIONAL_ASSETS.md`

## Optional assets and attribution

The initial handoff contains source and small retained scientific records only. Original images, model weights, adaptations, model archives and private application state are excluded. The Inspector can display its 940-row comparison and save/export metadata without them. This guide records the 3 October 2026 asset audit; it is not legal clearance, acquisition approval or a download script.

For practical instructions, see the `TEAM_ASSET_SETUP.md` section above in this document.
Request project-trained checkpoints, adapters and large experiment outputs from
the project owner only when needed. Download upstream bases and source datasets
directly using the documented pins, retaining their notices. Neither route puts
large files in Git or substitutes for exact prepared-data/runtime verification.

### What is unavailable without more assets

| Function | Additional requirement | Current handoff status |
|---|---|---|
| Inspector image previews | Exact 940 target members, original SHA-256 bindings and Pillow. | Images excluded; metadata-only cards remain usable. |
| Earlier source collection | The admitted source manifest and selected original source images. | Not the Inspector target set; excluded optional workflow. |
| Compact/DINO prediction | Exact accepted checkpoint, receipt, admission, producer closure and native dependencies. | Weights excluded; source alone is not a runnable model bundle. |
| OpenCLIP search | Pinned checkpoint plus OpenCLIP config/tokenizer and dependencies. | Excluded optional model. |
| Qwen description | Exact local Qwen4B snapshot/metadata and verified Apple MPS FP16 runtime. | Excluded optional model; no CUDA/Windows substitution is supplied. |

The default Test Bench admits user-selected images with Pillow, but admission/preview is not inference. Its five-view specialist checks need the exact Compact/DINO assets above. Live Qwen classification additionally requires its **own** two-case, producer-bound MPS/FP16/eager acceptance receipt; caption receipts and retained CUDA predictions cannot substitute. This folder contains neither weights nor native acceptance receipts. Do not run `scripts/testbench_acceptance.py` as a setup check or copy another machine's receipt to enable the button. Existing app deployment success does not establish relocated native readiness.

The new classifier pins 384-square preparation, 144 image tokens, context 2048, greedy one-beam generation with at most 32 new tokens, and exact three-label parsing. No quantization/device/model fallback is part of this handoff. The 300-second worker bound is a limit, not a latency promise. Missing assets keep classification unavailable; retained Inspector metadata still works.

### Dataset sources and notices

The included target manifests identify 842 PlantCity, 39 PlantSeg and 59 Imtiaz comparison records. Image paths and digests identify historical prepared members; they are not permission to download replacements or redistribute pixels. Prepared/re-encoded images and embedded preview exports are derivatives/copies that still need appropriate rights and notices.

* **PlantCity:** [Mendeley version 2](https://data.mendeley.com/datasets/w8kh2xkspx/2), DOI `10.17632/w8kh2xkspx.2`, Codewithsk Muhammad Sheraz Khan. Member A's dated publisher check records **CC BY 4.0**. Any later permitted image transfer must retain author/source/version, license link, exact source joins and modification notice, without implying endorsement.
* **PlantSeg:** [official release v7](https://zenodo.org/records/17719108), DOI `10.5281/zenodo.17719108`; Tianqi Wei, Zhi Chen, Xin Yu, Scott Chapman, Paul Melloy and Zi Huang. The retained publisher JSON records **CC BY-NC 4.0**; the audit's rendered-page check did not independently expose the license identifier. Specific noncommercial use/hosting and underlying web-image rights remain unresolved for transfer. Excluded from the initial image payload, which is empty.
* **Imtiaz:** [Mendeley version 2](https://data.mendeley.com/datasets/bpfd9cns5g/2) and [author Roboflow version 1](https://universe.roboflow.com/ahmed-imtiaz-htzgn/tomato-leaf-multi-disease/dataset/1); Ahmed Imtiaz, Fahad Bin Islam Swapnil, Syed Rayhan Masud and Debajoyti Karmaker. Both publisher/author declarations checked by Member A record **CC BY 4.0**. Preserve the accepted recovery/image/annotation joins; a generic current download is not a substitute for the 59 admitted records.
* **PlantVillage:** relevant to an optional source library, not these 940 target images. The historical pinned source declaration records **CC-BY-SA-3.0**; a fresh pinned-source check was unsuccessful in the audit. Rights and exact admission remain unresolved for sharing; exclude from this initial handoff.

The optional training-source library contains 580 training images, with 138 separate exposed validation images. Do not treat all 718 source-manifest entries as training, and do not interchange them with the 940 comparison cases. Original dataset/recovery/license receipts remain in the audited study archive and are not all included in this small handoff.

### Model sources and retained identities

| Model or adaptation | Attribution / identity | Admission boundary |
|---|---|---|
| Qwen3-VL-4B-Instruct | [Exact Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/blob/ebb281ec70b05090aa6165b016eac8ec08e71b17/README.md), revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`, Apache-2.0 declaration. | Obtain independently only when separately authorized; retain full applicable license/notices and HF file metadata. The audit found a README but no standalone LICENSE/NOTICE in the local enumerated snapshot. The current app description requires Apple MPS FP16; that machine's acceptance is not transferable proof. |
| DINOv2 ViT-S/14 | Meta AI; [exact upstream license](https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/LICENSE), source revision `7764ea0f912e53c92e82eb78a2a1631e92725fc8`, Apache-2.0. | Base encoder, 14 admitted author-source/license entries, local admission and accepted adaptation are separate dependencies. Retain notices and modification attribution. |
| OpenCLIP ViT-B-32 / LAION-2B | [LAION model card](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K), MIT declaration; credits Romain Beaumont/OpenCLIP. | Record the model-card revision and full MIT notice before a later asset transfer. The code pins checkpoint SHA/size; OpenCLIP 3.3.0 package config and BPE tokenizer are also required. This does not clear underlying LAION image rights. |
| Project compact checkpoint and DINO adaptation | Project-generated accepted states with original receipt/provenance bindings. | Project checkpoint redistribution terms remain unresolved; exclude until a specific distribution/notice decision. An upstream model license alone is not that decision. |

No Qwen or LoRA weights are needed to view the Inspector's retained pretrained/LoRA comparison. Large original snapshot and scientific archive sizes do not need to be reproduced in the collaboration folder.

### Later admission, if a feature is selected

Before a later optional feature is enabled, its owner should identify the exact required members, rights/access terms, model/source revision, accepted SHA-256s, receipt and producer dependencies. Obtain any allowed assets independently through the publisher or approved project custody route. Preserve license text/notices, authorship, modification and source joins alongside the payload. Then validate paths/bytes and the specific runtime using the established contract; no fallback model, arbitrary snapshot directory or rewritten historical evidence is acceptable.

Some DINO admission locators are historical absolute paths. Its accepted loader supports changing only `source_root` and `weights_path` in a separate local admission while retaining the original fit admission and non-path identity. Do not edit the preserved original, or use broad text replacement to make metadata look portable. For other workflows, follow their exact source contract rather than assuming the same relocation rule applies.

These are future admission requirements, not permission to acquire or execute anything now. The handoff provides no new project-wide open-source license and no assurance that every underlying dataset image is rights-cleared. Private access does not remove attribution, noncommercial, institutional or other applicable obligations.
