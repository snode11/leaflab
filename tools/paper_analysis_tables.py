"""Run the evidence table generator with repository inputs and output paths."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RETURNS = Path("outputs/ravd/returns")
EVIDENCE_INPUTS = Path("paper/ijcai2027/evidence/inputs")
TEST_TABLES_DIR = Path("paper/ijcai2027/tables/generated_test")

_PRIOR = RETURNS / "20261212_类别先验置换对照"
_SWAP = RETURNS / "20261210_补充实验汇总/runs/w2_tau_swap"
_INPUT_FILES = {
    "stage1_report.json": RETURNS / "20261209_analysis_v1_测试集正式结果/report/analysis_test_report.json",
    "stage2_report.json": RETURNS / "20261212_Stage2_CUB验证/results.json",
    "benchmark_w5.json": RETURNS / "20261210_补充实验汇总/w5_benchmark_mmapfix/benchmark.json",
    "effb0_dev_contrasts.json": RETURNS / "20261209_EffB0_E4/contrasts.json",
    "cars_val_summary.json": RETURNS / "W8_Cars_开发集/validation_summary.json",
    "decomp_cub_air.json": RETURNS / "20261209_E4区域目标表/decomposition.json",
    "decomp_cars.json": RETURNS / "W8_Cars_开发集/decomposition.json",
    "prior_freeze.json": _PRIOR / "frozen.json",
    "prior_report.json": _PRIOR / "results.json",
    "prior_config.json": _PRIOR / "configs/prior_cub_class_mean_perm_s101.json",
    "prior_cars_sensitivity.json": RETURNS / "20261213_类别先验置换_Cars去重敏感性/results.json",
    "cars_sensitivity.json": RETURNS / "20261211_Cars_去重敏感性/results.json",
    "swap_cub.json": _SWAP / "w2_tauswap_cub_t2p85_dinov2_mnv3l_region_uniform_s101/config.json",
    "swap_aircraft.json": _SWAP / "w2_tauswap_aircraft_t0p75_dinov2_mnv3l_region_uniform_s101/config.json",
}


def _load_generator():
    source = REPO / EVIDENCE_INPUTS.parent / "generate_tables.py"
    if not source.is_file():
        raise ImportError(f"Missing {source}. Link the paper/ checkout to use the table generator.")

    # A private module keeps the figure renderer's standalone import independent.
    spec = spec_from_file_location("_paper_analysis_generator", source)
    module = module_from_spec(spec)
    module._layout = dict(root=REPO, inputs=EVIDENCE_INPUTS, tables=TEST_TABLES_DIR, files=_INPUT_FILES)
    spec.loader.exec_module(module)
    return module


_generator = _load_generator()
ANALYSIS_REPORT = _generator.STAGE1_REPORT
BENCHMARK = _generator.BENCHMARK_W5
DECOMPOSITION = _generator.DECOMP_CUB_AIR
main = _generator.main


def __getattr__(name):
    return getattr(_generator, name)


if __name__ == "__main__":
    raise SystemExit(main())
