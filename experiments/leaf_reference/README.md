# Tomato leaf reference experiment

A small, local experiment: mark a concern area and a comparison area on the same leaf, then test whether relative appearance helps recognition across datasets.

**Priority: GPU preparation first; the interactive website is deferred.** The sample GPU configuration is deliberately blocked until actual data, protocol and remaining budget are ready. No instance restart is authorized by this file.

The comparison area is ordinary-looking tissue, not confirmed healthy tissue. The supported disease menu is early blight, late blight and leaf mold. This is not a field diagnosis or treatment tool.

## Headless workflow before renting a GPU

1. Prepare the existing images as small manifests. Image files are referenced, not copied.
2. Have two people independently mark the same 60 pilot photographs. They may use any suitable marking tool and supply the documented annotation JSON; a custom website is not required.
3. Check reference availability, agreement and local CPU runtime.
4. Only if that is useful, finish the larger annotation set and lock the training/evaluation protocol. Review remaining budget before restarting the instance.

Leaf/non-leaf filtering and region marking are separate inputs. A confirmed review of the complete image folder may supply eligibility through an exclusion list; preserve its exact filenames and confirmation rather than asking the reviewer to repeat that work. Generic non-leaf exclusions need not be guessed as fruit, stems or whole plants. Region boxes and reference availability still require genuine entries.

For a source-only screen, import full-inventory eligibility decisions together with region annotations for the retained **source train/validation** images. External/test region annotations can wait until that later evaluation stage. Do not use a trimmed pilot as the full training inventory. Pilot annotation files bind to the exact pilot; expanded source annotations bind to the original full inventory. The importer creates the correctly bound training derivatives.

Completing software tests is not proof that the method improves accuracy. Pilot markings and leaf-only decisions must be genuine human work, not generated placeholders.

The five controlled conditions are `raw_crop`, `gray_world`, `raw_pair`, `rgb_relative` and `log_relative`. These use concern selections and must not be presented as unassisted whole-image methods. A first source-only screen uses one seed; the later 15-fit three-seed study is conditional on feasibility, protocol and budget. Additional ResNet/Qwen/Gemma comparisons are downstream work, not silently included in this first screen.

Planning creates no outputs and does not load a model:

```sh
python -m experiments.leaf_reference.queue --config experiments/leaf_reference/gpu_config.json
```

Exit 2 lists unresolved inputs/approvals, rather than starting a job. The template's ten epochs, batch size and learning rate are proposed screen settings, not a locked scientific protocol. Set the image root and input paths for the machine where they will actually run. Keep original IDs, labels, split roles and image hashes.

The configured `pilot_manifest` must be the exact panel used to generate `readiness_report`. A passing report for an older panel is refused. Keep that pilot with the run's producer records.

Only after the data and budget checks pass, on an already-started CUDA instance:

```sh
python -m experiments.leaf_reference.launch --config experiments/leaf_reference/gpu_config.json
```

This starts a sequential detached process, not a rental. Closing SSH will not send it a terminal hangup. The queue has one output lock, skips verified completed jobs, retains failed-attempt logs, and keeps its original elapsed-time clock across resumption. Do not change its scientific configuration or code midway through a run.

**The timeout stops computation, not provider billing.** Count setup, storage, transfer, prior experiments and the API reserve when deciding the remaining GPU allowance. Stop the instance only after the required results have been safely backed up; this launcher does not perform provider lifecycle actions.

When the queue is complete, export selected checkpoints for every reported condition/seed, predictions and small producer records:

```sh
python -m experiments.leaf_reference.export results --run results/leaf_reference_source_screen --output leaf_reference_results.tar.gz
```

The export excludes rolling resume checkpoints, copied images, virtual environments and large base models. Keep the existing canonical image store; model/data identifiers alone are not an offline backup. Report generation and APIs need not keep a GPU rented.

## Local environment and deferred website

Use Python 3.11 with the dependencies in `requirements.txt`. The existing project environment can be reused; do not install another environment merely to duplicate it. Run commands from the checkout root, the directory containing `experiments`.

The UI is a retained draft, **not part of the headless package**. Browser integration and end-to-end verification are deferred. Use `ANNOTATION_INSTRUCTIONS.md` and its JSON contract with a suitable local marking tool. Two pseudonyms must represent two actual independent people, not two sessions by the same person.

Dependency pins were checked on the Mac CPU environment, not on a new Linux/CUDA runtime. Before a paid batch, the chosen rental image still needs a short source-only CUDA smoke. ImageNet encoder weights must be obtained separately and declared locally; the package includes no pretrained model. Relative RGB/log maps are not passed through the RGB controls' ImageNet channel normalization.

## Scientific boundaries

- Newly prepared inventories start with pending eligibility. A separately recorded complete human review establishes leaf-only eligibility; it does not establish reference availability.
- The pilot is selected before checking whether a reference exists. If organ filtering changes its eligible population, declare a new pilot version before region marking and preserve the original. Once region marking starts, do not replace difficult or unavailable cases.
- Existing PlantCity and Imtiaz results have already been examined. New follow-up on those sources is exploratory, not an untouched confirmatory test.
- PlantSeg disease masks do not prove that their complement is healthy leaf tissue.
- The pilot is a usability/selection screen, not enough training annotations for the full study.
- The compact model and all controls must be trained/evaluated on the new admitted cohort. Old predictions are not reused.

## Storage

Keep one original image store, small annotation/manifests, and selected weights for each reported condition and seed. During training keep only the selected checkpoint and one rolling resume checkpoint. Do not package environments, base VLM copies or every epoch. Nothing here deletes historical files.

Development tests remain in `tests/leaf_reference`; they are not required in a later student submission. The preparation contract records component ownership and the later experimental gates. The source package deliberately excludes the deferred app and browser assets.
