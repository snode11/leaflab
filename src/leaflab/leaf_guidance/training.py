"""Bounded cached-feature training; classifier/encoder weights are never loaded."""
from dataclasses import asdict,dataclass
import copy
import numpy as np
import torch
from torch.nn import functional as F

from .contracts import validate_pack,require,digest,TEACHERS
from .features import fit_transform,features
from .student import GuidedStudent,losses
from .evaluation import error_labels,calibrate,summarize


@dataclass(frozen=True)
class Config:
    dimensions:int=32
    epochs:int=60
    seed:int=17
    teacher:str='qwen'
    guidance_weight:float=1.
    learning_rate:float=.001
    coverage:float=.9
    shuffled:bool=False

    def validate(self):
        require(type(self.dimensions) is int and 1<=self.dimensions<=64,'invalid projection size')
        require(type(self.epochs) is int and 1<=self.epochs<=300,'invalid epoch budget')
        require(type(self.seed) is int and 0<=self.seed<2**32,'invalid seed')
        require(self.teacher in (*TEACHERS,'labels_only'),'invalid teacher')
        require(type(self.shuffled) is bool,'explicit shuffled flag required')
        for v,lo,hi in ((self.guidance_weight,0,10),(self.learning_rate,1e-6,.1),(self.coverage,1e-6,1)):
            require(type(v) in (int,float) and np.isfinite(v) and lo<=v<=hi,'invalid finite training setting')


def tensors(rows,transform):
    values=[features(r,transform) for r in rows]
    return (torch.from_numpy(np.stack([v['tokens'] for v in values])),
            torch.from_numpy(np.stack([v['context'] for v in values])),
            torch.from_numpy(error_labels(rows)))


def train(pack,config=Config()):
    validate_pack(pack);config.validate()
    roles={role:[r for r in pack['rows'] if r['role']==role] for role in ('fit','tune','calibration')}
    require(all(len(v)>=2 for v in roles.values()),'Fit, Tune and Calibration each need at least two rows')
    require(len(set(error_labels(roles['fit'])))==2,'Fit needs both correct and incorrect predictions')
    transform=fit_transform(roles['fit'],config.dimensions)
    batches={k:tensors(v,transform) for k,v in roles.items()}
    targets=np.zeros((len(roles['fit']),12,3),dtype=np.float32)
    masks=np.zeros_like(targets,dtype=bool)
    if config.teacher!='labels_only':
        require(all(config.teacher in r['guidance'] for r in roles['fit']),'missing guidance; no fallback')
        targets=np.array([r['guidance'][config.teacher]['values'] for r in roles['fit']],dtype=np.float32)
        masks=np.array([r['guidance'][config.teacher]['mask'] for r in roles['fit']],dtype=bool)
        require(masks.any(),'no valid guidance targets')
        if config.shuffled:
            permutation=np.random.default_rng(config.seed).permutation(len(targets))
            targets,masks=targets[permutation],masks[permutation]
    target=torch.from_numpy(targets);mask=torch.from_numpy(masks)
    prior_threads=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(config.seed)
            model=GuidedStudent(4*config.dimensions+3,config.dimensions+3)
            optimizer=torch.optim.Adam(model.parameters(),lr=config.learning_rate)
            best=float('inf');state=None;best_epoch=0
            for epoch in range(config.epochs):
                model.train();optimizer.zero_grad(set_to_none=True)
                logits,aux,_=model(*batches['fit'][:2])
                loss,_=losses(logits,batches['fit'][2],aux,target,mask,config.guidance_weight)
                require(bool(torch.isfinite(loss)),'nonfinite training loss')
                loss.backward();optimizer.step();model.eval()
                with torch.no_grad():
                    tune=float(F.binary_cross_entropy_with_logits(model(*batches['tune'][:2])[0],batches['tune'][2]))
                if tune<best:
                    best=tune;best_epoch=epoch+1;state=copy.deepcopy(model.state_dict())
            require(state is not None,'no finite Tune checkpoint')
            model.load_state_dict(state)
            with torch.no_grad(): scores=model(*batches['calibration'][:2])[0].sigmoid().numpy().tolist()
            calibration=calibrate(roles['calibration'],scores,config.coverage)
            bundle=dict(schema_version=1,kind=pack['kind'],admission='not_validated_for_deployment',
                profile=copy.deepcopy(pack['profile']),transform=transform,config=asdict(config),
                weights={k:v.tolist() for k,v in state.items()},calibration=calibration,
                provenance=dict(development_sha256=digest([r for r in pack['rows'] if r['role']!='test']),
                    fit_ids=[r['sample_id'] for r in roles['fit']],tune_ids=[r['sample_id'] for r in roles['tune']],
                    best_epoch=best_epoch,selection='minimum Tune error BCE; no Test use'))
            report=dict(kind=pack['kind'],parameters=sum(p.numel() for p in model.parameters()),
                best_epoch=best_epoch,tune_error_bce=best,valid_guidance_values=int(masks.sum()),
                calibration=summarize(roles['calibration'],scores,calibration['threshold']),
                notice='Calibration is not independent test evidence. No app policy is admitted.')
            return bundle,report
    finally: torch.set_num_threads(prior_threads)
