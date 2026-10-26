# Tomato Disease Classification: Results Summary

21 September 2026

**Classes:** early blight, late blight and leaf mold. **Current scope:** leaves and fruit; these are not leaf-only results.

## Study data

| Dataset | Training | Validation | Test | Use |
|---|---:|---:|---:|---|
| PlantVillage | 426 | 119 | 0 | Initial training |
| PlantSeg | 205 | 31 | 52 | Adaptation and source-test diagnostic |
| PlantCity | 0 | 0 | 842 | Main external test |
| Imtiaz | 0 | 0 | 59 | Secondary external test |
| **Total** | **631** | **150** | **953** | |

## Main external results: PlantCity

842 images: 318 early blight, 214 late blight and 310 leaf mold.

| Model and learning setup | Accuracy (%) | Macro-F1 (%) |
|---|---:|---:|
| Qwen3-VL-8B, ordinary LoRA fine-tuning | **70.59 ± 2.64** | **68.22 ± 1.78** |
| EfficientNet-B0, full-network fine-tuning | 47.11 ± 1.58 | 47.07 ± 2.09 |
| ResNet50, ordinary full-network fine-tuning | 47.15 ± 1.73 | 46.81 ± 1.25 |
| ResNet50, linear probe with fixed backbone | 41.53 ± 4.84 | 36.13 ± 6.86 |
| Gemma 3 4B IT | 43.59 | 35.68 |
| Qwen3-VL-8B | 40.97 | 32.15 |
| Handcrafted SVM | 37.77 | 30.52 |
| OpenCLIP ViT-B/32 | 38.36 | 29.44 |
| Qwen3-VL-4B | 38.48 | 20.88 |

Trained neural models: mean ± sample SD over three seeds. Other rows: one run. Unmarked Qwen, Gemma and OpenCLIP rows use pretrained weights without task-specific fine-tuning.

## Five fine-tuning conditions

PlantCity macro-F1 (%), mean ± SD over three seeds. Qwen8B uses LoRA; ResNet50 uses full-network fine-tuning.

| Training condition | Qwen8B | ResNet50 |
|---|---:|---:|
| Ordinary classification | 68.22 ± 1.78 | 46.81 ± 1.25 |
| Random-region augmentation | 68.16 ± 2.34 | 47.75 ± 5.08 |
| Random-paired: augmentation + consistency | 68.06 ± 2.97 | 47.49 ± 4.96 |
| Lesion-protected augmentation | 68.65 ± 1.70 | 46.90 ± 4.14 |
| Lesion-paired: augmentation + consistency | 67.44 ± 3.40 | 47.62 ± 3.99 |

### Lesion-paired minus random-paired

| Comparison | F1 difference (percentage points) | 95% confidence interval |
|---|---:|---:|
| Qwen8B: primary | −0.62 | −1.66 to +0.39 |
| ResNet50: replication | +0.14 | −1.09 to +1.35 |

No demonstrated improvement: both intervals include zero. Intervals use 10,000 paired, label-stratified image-group bootstrap resamples, conditional on the three fitted seeds.

## Selected results on the other tests

Macro-F1 (%); trained values are mean ± SD over three seeds.

| Condition | PlantSeg: 52 images | Imtiaz: 59 images |
|---|---:|---:|
| Qwen8B, ordinary fine-tuning | 83.83 ± 1.60 | 33.10 ± 3.40 |
| Qwen8B, lesion-paired | 89.15 ± 0.89 | 33.43 ± 4.52 |
| Gemma 3 4B IT | 39.67 | 49.12 |

Imtiaz: 36 early blight, 22 late blight and **one leaf-mold image**. PlantSeg is a same-source diagnostic, not an independent external test.

Kimi, OpenAI and Netrokona: not evaluated; no results included.

## Sample photographs

23 actual study inputs, selected for clarity without consulting predictions. Columns: early blight, late blight, leaf mold. Labels are dataset-supplied; images are illustrative, not prevalence-weighted. Source markings are retained; no cropping or retouching.

![PlantVillage: six training examples](assets/2026-09-21_plantvillage_gallery.jpg)

![PlantSeg: six training examples, including leaves and fruit](assets/2026-09-21_plantseg_gallery.jpg)

![PlantCity: six external-test examples](assets/2026-09-21_plantcity_gallery.jpg)

![Imtiaz: five external-test examples; only one leaf-mold image](assets/2026-09-21_imtiaz_gallery.jpg)

Dataset credits: [PlantVillage](https://github.com/spMohanty/PlantVillage-Dataset), [PlantSeg](https://doi.org/10.5281/zenodo.17719108), [PlantCity](https://doi.org/10.17632/w8kh2xkspx.2), [Imtiaz et al.](https://doi.org/10.17632/bpfd9cns5g.2).

Source: [September numerical results](../analysis/tomato_image_pair_20260921/main_metrics.json).
