"""Create the compact, source-preserving catalogue navigation for the team pack."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'catalog/research-studies.json'
TARGET = ROOT / 'docs/presentation/LEAFLAB_RESEARCH_HISTORY_INDEX_20261102.md'


def main():
    raw = SOURCE.read_bytes()
    data = json.loads(raw)
    records = data['studies']
    assert len(records) == 38
    assert len({r['id'] for r in records}) == 38
    lines = [
        '# LeafLab: the complete retained research index', '',
        'Aligned team edition - 2 November 2026', '',
        'This index preserves all 38 records in the research catalogue, including negative findings, failed attempts and engineering work. The order is a navigation order, not a claim that every stage was prospectively planned or that there are 38 independent positive experiments. Do not combine their different populations into one score.', '',
        'Start with the whole-project guide. Use this index when someone asks where an earlier direction went. Original report paths identify the complete repository record; not every historical raw report is duplicated in this lightweight pack. The included Evidence folder contains the current compact reports used by the presentation.', '',
        f'Catalogue SHA256: `{hashlib.sha256(raw).hexdigest()}`. Summaries below reproduce the catalogue wording, not a new statistical analysis.', '',
    ]
    for number, rec in enumerate(records, 1):
        lines += [f'## {number:02d}. {rec["title"]}', '',
                  f'**Record:** `{rec["id"]}`. **Status:** `{rec["status"]}`. **Recorded date:** {rec["date"]}.', '',
                  f'**Population:** {rec["population"]}', '',
                  f'**Retained conclusion:** {rec["claim"]}', '',
                  '**Limits:** ' + ' '.join(rec['limitations']), '',
                  '**Original sources:**', '']
        for source in rec['sources']:
            lines += [f'- `{source["path"]}`']
        lines += ['']
    lines += [
        '## Later work and communication updates', '',
        'These are listed separately rather than silently changing the 38-record catalogue count.', '',
        '| Work | Why it matters | Source in the complete repository |',
        '| --- | --- | --- |',
        '| Flowers feature transfer | Twelve 20-epoch B/C/F/F-shuffle fits. F adds features to B; the primary F-C contrast did not support promotion. | `docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md` |',
        '| Adaptive measurement diagnosis | A saved-data audit investigated the near-zero qualification counts; it did not repair the original benefit gates. | `docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md` |',
        '| Tomato public-photo and background checks | Separate diagnostic/input-sensitivity populations, not pooled with the historical 138 development photos. | `docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md` |',
        '| Working image demo | Explicit native Run, exact completed Load, input editing, comparison and branch inspection. Engineering evidence, not a new scientific accuracy result. | `docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md` |',
        '| This aligned team pack | One narrative, 44 editable main slides, short member scripts, whole-project guide and separate Q&A. No new training or result. | `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md` |', '',
        'Dates in older catalogue entries may be archive/index dates. Follow each source’s own scope. Historical availability checks do not guarantee that all model assets or services are currently running.', '',
    ]
    TARGET.write_text('\n'.join(lines))
    rendered = TARGET.read_text()
    assert all(rendered.count(f'**Record:** `{r["id"]}`') == 1 for r in records)
    print(json.dumps({'target': str(TARGET), 'records': len(records), 'bytes': TARGET.stat().st_size}))


if __name__ == '__main__':
    main()
