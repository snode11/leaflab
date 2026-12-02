"""Generated policy/runtime evidence; never a production admission."""
from copy import deepcopy


def policy_document():
    from leaflab.selective.contracts import BANK_ID, TASK_TEXTS, CONTRAST_TEXTS
    s = [-.5 + i / 10 for i in range(10)]
    m = [.5 + i / 25 for i in range(10)]
    return dict(schema_version=1, policy_id='generated-policy',
        kind='operational_supported_cdf', verification='generated_fixture',
        bank_id=BANK_ID, task_texts=list(TASK_TEXTS), contrast_texts=list(CONTRAST_TEXTS),
        scope_reference=sorted(s), msp_reference=sorted(m), tau=.2, coverage_target=.9,
        calibration=dict(population_id='generated', population_sha256='a'*64,
            sample_ids=[f's{i}' for i in range(10)], group_ids=[f'g{i}' for i in range(10)],
            reference_scope=['supported']*10, scope_scores=s, msp_scores=m,
            fitting_ancestry=['fit'], selection_ancestry=['selection'],
            calibration_group_ids=[f'g{i}' for i in range(10)],
            evaluation_group_ids=['evaluation'], exposure='generated',
            cdf_convention='count-leq-image-weighted-v1'),
        scope_identity={'fixture':'scope'}, specialist_identity={'model':'compact','fixture':'compact'},
        native_acceptance=None)


def generated_policy():
    from leaflab.selective.policy import policy_from_dict
    return policy_from_dict(deepcopy(policy_document()))


class Scope:
    def __init__(self,root,*,score=.6):
        self.score=score;self.calls=[];self.closed=False
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def identity(self):return {'fixture':'scope'}
    def encode_text(self,text):
        import math
        from leaflab.selective.contracts import TASK_TEXTS
        self.calls.append('text');x=self.score if text in TASK_TEXTS else .1
        return [x,math.sqrt(1-x*x)]+[0.]*510
    def encode_image(self,data):self.calls.append('image');return [1.,0.]+[0.]*510


class Specialist:
    def __init__(self,model,*,legacy_root,probs=(.1,.8,.1)):
        self.probs=probs;self.closed=False;self.calls=0
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def predict(self,data):
        import hashlib
        from leaflab.inference.contracts import PredictionResult,canonical,LABELS
        self.calls+=1
        return PredictionResult('compact',hashlib.sha256(data).hexdigest(),'success',
            self.probs,LABELS[max(range(3),key=self.probs.__getitem__)],
            canonical({'model':'compact','fixture':'compact'}))
