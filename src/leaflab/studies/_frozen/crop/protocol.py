"""Reproducible crop protocol bound to the retained score-diagnostic cohort."""
import copy
from leaflab.studies._frozen.score.protocol import validate_protocol as validate_parent
from leaflab.studies._frozen.score.protocol import require, SEEDS, digest
from .geometry import make_pool

NAMES=tuple(f'{s}-equal_uniform' for s in SEEDS)
SCHEMA='leaflab_crop_pair_opportunity_v1'
RULES=('wider','max_separation')


def build_protocol(parent,geometry):
    validate_parent(parent)
    rows=parent['calibration']+parent['evaluation']
    require(set(geometry)=={r['image_id'] for r in rows},'geometry cohort differs')
    photos=[]
    for row in rows:
        g=geometry[row['image_id']]
        require(set(g)=={'grid','width','height','regions'},'geometry fields differ')
        pool=make_pool(g['grid'],(g['width'],g['height']))
        require(g['regions']==pool['boxes'][:2],'archived original pair differs')
        photos.append(dict(**copy.deepcopy(row),geometry=copy.deepcopy(g),pool=pool))
    count=len(NAMES)*sum(len(r['pool']['pairs']) for r in photos)*3
    require(count<=18630,'crop work exceeds frozen upper bound')
    return dict(schema=SCHEMA,kind=parent['kind'],parent=copy.deepcopy(parent),parent_sha256=digest(parent),
        checkpoint_names=list(NAMES),photos=photos,candidate_sequences=count,max_candidate_sequences=18630,
        training_updates=0,held_test=False,offsets=[0,0,0],views=3,image_tokens=432,
        candidate_rule='original_wider1.5_separated_farthest2_v1',pair_order='ascending_candidate_index',
        interaction_analysis='strict_margin_reversals_fixed_focal_and_partner_slots_v1',
        scoring=parent['scoring'],oracle_deployable=False,
        limitations=parent['limitations']+['Correctness oracle uses truth; it is not a deployable selector.',
            'Candidate-pool opportunity is exploratory, not evidence that a selector can learn it.',
            'Partner rank reversals may reflect model/numerical sensitivity; repeatability is not independent confirmation.',
            'Archived greedy and canonical-answer likelihood are distinct decision rules.'])


def validate_protocol(value):
    require(isinstance(value,dict) and value.get('schema')==SCHEMA,'wrong crop protocol')
    geometry={r['image_id']:r['geometry'] for r in value['photos']}
    require(value==build_protocol(value['parent'],geometry),'crop protocol changed')
    return value
