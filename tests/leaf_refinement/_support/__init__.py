def budget():
    return dict(started_at=0.,deadline=1000.,max_compute_seconds=900.,preservation_seconds=10.,
                cumulative_ceiling='300',observed_spend='30',outstanding='0',reserve='120',
                hourly_rate='0.5',storage_transfer='1',
                job_seconds=dict(source_fit=1.,decision=1.,final_fit=1.,target_predict=1.))


def fixture():
    records = []
    for fold in range(3):
        for source in ('plantvillage', 'plantseg'):
            for label in ('early_blight', 'late_blight', 'leaf_mold'):
                for group in range(4):
                    key = f'{fold}-{source}-{label}-{group}'
                    records.append(dict(image_id=key, dataset_id=source, label_id=label,
                                        group_id=key, image_sha256='a'*64, split='train', fold=fold))
    identities = {arm:dict(producer_sha256=char*64, model_recipe_sha256=char*64)
                  for arm,char in zip(('I','P','A','M'),'bcde')}
    for arm in ('P','A','M'):
        identities[arm]['runtime_identity']=dict(arm=arm,encoder_sha256='7'*64,preprocess_sha256='8'*64,engineering_only=True)
    authority = dict(schema_version=1, synthetic=True, labels=['early_blight','late_blight','leaf_mold'],
                     source_manifest_sha256='f'*64, fold_map_sha256='1'*64, records=records)
    streams = {}
    for arm in identities:
        rows = []
        for item in records:
            row = dict(item)
            correct = arm=='M' or (arm in ('P','A') and not item['image_id'].endswith('-0')) or (arm=='I' and item['image_id'].endswith(('-2','-3')))
            label = item['label_id'] if correct else authority['labels'][(authority['labels'].index(item['label_id'])+1)%3]
            row.update(labels=authority['labels'], probabilities=[float(x==label) for x in authority['labels']], predicted_label=label)
            rows.append(row)
        streams[arm] = dict(schema_version=1, synthetic=True, identity=identities[arm],
                            source_manifest_sha256='f'*64, fold_map_sha256='1'*64, rows=rows)
    examples=[{k:r[k] for k in ('image_id','group_id','dataset_id','label_id','image_sha256')}
              for r in records if r['fold']==0 and r['image_id'].endswith(('-0','-1'))]
    cpu=dict(schema_version=1,kind='leaf_refinement_cpu_feasibility',stage='initialized_engineering',complete=True,
             device='cpu',threads=2,precision='float32',source_manifest_sha256='f'*64,warmups=3,repetitions=20,
             p95_limit_seconds=5.,rss_limit_bytes=2147483648,peak_rss_bytes=1000,examples=examples,passed=True,
             graphs={arm:dict(model_identity=identities[arm]['runtime_identity'],cold_load_seconds=.1,passed=True,
                              cases=[dict(image_id=r['image_id'],mode=mode,latency_seconds=[.01]*20,p95_seconds=.01,passed=True)
                                     for r in examples for mode in ('automatic','focus')]) for arm in ('P','A','M')})
    return authority, streams, identities, cpu
