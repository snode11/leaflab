"""Provisional fixed controls; native use requires separate Main/C adoption."""
from dataclasses import dataclass, replace
import hashlib
import math
import os
from pathlib import Path
import weakref
import numpy as np
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from . import specialist
from .teacher_pixels import RGBView, rgb_digest
from .qwen_teacher_scoring import (LocalQwenTeacher, ScoringFailure, EncodedCandidate,
    answer_positions, sequence_score, normalize_scores, ViewScore, PROMPT_ID, MODEL_ID, REVISION)

ALTERNATIVE_RECIPE = dict(operator='rgb224-global-mean-fill-integer-nearest-even-v1',
    shape=[224,224,3], source='unedited-original', arithmetic='exact-integer',
    rounding='nearest-even', apply='same-frozen-box-only', outside='unchanged')
ALTERNATIVE_RECIPE_ID = n.canonical_digest(ALTERNATIVE_RECIPE)

def round_mean(total, count):
    if type(total) is not int or type(count) is not int or total < 0 or count <= 0:
        raise ReliabilityError('exact nonnegative channel sum required')
    quotient, remainder = divmod(total,count)
    return quotient + int(2*remainder > count or (2*remainder == count and quotient % 2 == 1))

def mean_fill(data, box):
    rgb_digest(data,224,224)
    if (type(box) is not tuple or len(box) != 4 or any(type(v) is not int for v in box)
            or not (0 <= box[0] < box[2] <= 224 and 0 <= box[1] < box[3] <= 224)
            or box[2]-box[0] != 56 or box[3]-box[1] != 56):
        raise ReliabilityError('frozen quarter-frame box required')
    array = np.frombuffer(data,dtype=np.uint8).reshape(224,224,3)
    fill = [round_mean(int(array[:,:,channel].sum(dtype=np.uint64)),50176) for channel in range(3)]
    output = array.copy()
    x,y,right,bottom = box
    output[y:bottom,x:right] = fill
    return output.tobytes()

@dataclass(frozen=True)
class AlternativeRGBView:
    sample_id: str
    view: str
    source_sha256: str
    frame_id: str
    geometry_id: str
    recipe_id: str
    width: int
    height: int
    rgb_bytes_sha256: str
    rgb_bytes: bytes

    def __post_init__(self):
        from leaflab.reliability.contracts import identifier
        identifier(self.sample_id)
        if self.view not in ('target','control') or self.recipe_id != ALTERNATIVE_RECIPE_ID:
            raise ReliabilityError('fixed mean-fill query required')
        for value in (self.source_sha256,self.frame_id,self.geometry_id,self.recipe_id,self.rgb_bytes_sha256):
            n._hex(value)
        if self.rgb_bytes_sha256 != rgb_digest(self.rgb_bytes,self.width,self.height):
            raise ReliabilityError('alternative RGB byte identity mismatch')

    def metadata(self):
        return {name:getattr(self,name) for name in self.__dataclass_fields__ if name != 'rgb_bytes'}

def prepare_mean_view(data, *, frame, observation, view):
    if type(frame) is not n.PreparedFrame or type(observation) is not n.ObservationEnvelope:
        raise ReliabilityError('typed retained frame/observation required')
    n.decode_frame(n.to_document(frame))
    replace(observation)
    if frame != observation.frame or view not in ('target','control'):
        raise ReliabilityError('exact alternative geometry required')
    edited = mean_fill(data,getattr(observation.geometry,view))
    return AlternativeRGBView(frame.sample_id,view,frame.content_sha256,
        n.canonical_digest(n.to_document(frame)),n.canonical_digest(n.to_document(observation.geometry)),
        ALTERNATIVE_RECIPE_ID,224,224,rgb_digest(edited,224,224),edited)

_CATALOG_ADMISSIONS = {}


@dataclass(frozen=True, eq=False)
class CatalogRetrieval:
    """One public catalog admission; unchanged query validation and rank math.

    Only validated immutable observations are retained. No arrays, learned
    index, approximate metric, caller trust flag or changed group eligibility.
    """
    catalog: specialist.BankCatalog
    manifest: n.RoleManifest
    spec: n.ProfileSpec
    profile: object

    def __post_init__(self):
        if type(self.catalog) is not specialist.BankCatalog:
            raise ReliabilityError('typed bank catalog required')
        admitted = specialist.validate_bank_catalog(dict(manifest_id=self.catalog.manifest_id,
            profile_id=self.catalog.profile_id, entries=[n.to_document(e) for e in self.catalog.entries]),
            manifest=self.manifest, spec=self.spec, profile=self.profile)
        object.__setattr__(self, 'catalog', admitted)
        self._register()

    def _register(self):
        key = id(self.catalog)
        def discard(reference):
            if _CATALOG_ADMISSIONS.get(key, (None,))[0] is reference:
                _CATALOG_ADMISSIONS.pop(key, None)
        _CATALOG_ADMISSIONS[key] = (weakref.ref(self, discard), os.getpid(),
            (self.catalog, self.manifest, self.spec, self.profile),
            hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

    def _require(self):
        record = _CATALOG_ADMISSIONS.get(id(self.catalog))
        if (record is None or record[0]() is not self or record[1] != os.getpid()
                or any(left is not right for left,right in zip(record[2],
                    (self.catalog, self.manifest, self.spec, self.profile)))
                or record[3] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
            raise ReliabilityError('catalog admission identity/process/source conflict')

    @classmethod
    def from_document(cls, document, *, manifest, spec, profile):
        admitted = specialist.validate_bank_catalog(document, manifest=manifest, spec=spec, profile=profile)
        # The public validator above, not a caller Boolean, is the issuing seam.
        result = object.__new__(cls)
        for name, value in dict(catalog=admitted, manifest=manifest, spec=spec, profile=profile).items():
            object.__setattr__(result, name, value)
        result._register()
        return result

    def normal(self, query, observation):
        self._require()
        if (type(query) is not n.RoleRow or query not in self.manifest.rows
                or query.role in ('bank', 'score_reference')):
            raise ReliabilityError('retrieval requires an admitted non-reference query')
        q = n.validate_observation(n.to_document(observation), manifest=self.manifest,
                                   spec=self.spec, profile=self.profile)
        if q.frame.sample_id != query.sample_id:
            raise ReliabilityError('query/catalog identity mismatch')
        eligible = [e for e in self.catalog.entries if e.output.group_id != query.component_id
                    and e.frame.sample_id != query.sample_id and e.frame.sample_id not in query.alias_ids]
        if not eligible:
            return specialist.ReferenceSelection('unavailable', None, None, self.spec.profile_id, None)
        ranked = []
        for e in eligible:
            distance = float(np.linalg.norm(np.asarray(q.output.global_descriptor)
                                            - np.asarray(e.output.global_descriptor)))
            if not math.isfinite(distance):
                raise ReliabilityError('nonfinite retrieval distance')
            ranked.append((distance, e.frame.sample_id, e))
        distance, sample, e = min(ranked, key=lambda item:item[:2])
        return specialist.ReferenceSelection('ok', sample, n.observation_id(e), self.spec.profile_id, distance)


def admitted_retrieval(catalog, *, manifest, spec, profile):
    """Reuse only a live admission issued here for the same immutable context."""
    record = _CATALOG_ADMISSIONS.get(id(catalog))
    current = None if record is None or record[1] != os.getpid() else record[0]()
    if current is not None and (current.catalog is catalog and current.manifest == manifest
                               and current.spec == spec and current.profile == profile):
        current._require()
        return current
    return CatalogRetrieval(catalog, manifest=manifest, spec=spec, profile=profile)


def retrieve_alternate(query, observation, catalog, *, manifest, spec, profile, retrieval=None):
    if retrieval is not None:
        if (type(retrieval) is not CatalogRetrieval or type(catalog) is not specialist.BankCatalog
                or retrieval.catalog.manifest_id != catalog.manifest_id
                or retrieval.catalog.profile_id != catalog.profile_id
                or retrieval.catalog.entries != tuple(sorted(catalog.entries,key=lambda value:value.frame.sample_id))
                or retrieval.manifest != manifest or retrieval.spec != spec or retrieval.profile != profile):
            raise ReliabilityError('alternate admission context conflict')
        primary = retrieval.normal(query, observation)
        admitted = retrieval.catalog
    else:
        primary = specialist.retrieve_normal(query,observation,catalog,manifest=manifest,spec=spec,profile=profile)
    if primary.status != 'ok':
        return primary
    if retrieval is None:
        admitted = specialist.validate_bank_catalog(dict(manifest_id=catalog.manifest_id,
            profile_id=catalog.profile_id,entries=[n.to_document(e) for e in catalog.entries]),
            manifest=manifest,spec=spec,profile=profile)
    main = next(e for e in admitted.entries if e.frame.sample_id == primary.sample_id)
    eligible = [e for e in admitted.entries if e.output.group_id not in
        (query.component_id,main.output.group_id) and e.frame.sample_id != query.sample_id
        and e.frame.sample_id not in query.alias_ids]
    ranked = []
    for entry in eligible:
        distance = float(np.linalg.norm(np.asarray(observation.output.global_descriptor)-
                                         np.asarray(entry.output.global_descriptor)))
        if not math.isfinite(distance):
            raise ReliabilityError('nonfinite alternate retrieval distance')
        ranked.append((distance,entry.frame.sample_id,entry))
    if not ranked:
        return specialist.ReferenceSelection('unavailable',None,None,spec.profile_id,None)
    distance,sample,entry = min(ranked,key=lambda value:value[:2])
    return specialist.ReferenceSelection('ok',sample,n.observation_id(entry),spec.profile_id,distance)

class ExpansionQwenTeacher(LocalQwenTeacher):
    """Accepted scoring math, explicit alternative type, never a forged main recipe."""
    def load(self, *, admitted_snapshot, runtime_recipe):
        if runtime_recipe.get('generated') is not True and self._factory is not None:
            raise ReliabilityError('native injected runtime forbidden')
        return super().load(admitted_snapshot=admitted_snapshot,runtime_recipe=runtime_recipe)
    def score(self, reference, query, *, on_forward):
        if self._runtime is None or self._closed or type(reference) is not RGBView or type(query) not in (RGBView, AlternativeRGBView):
            raise ReliabilityError('loaded teacher and bound RGB views required')
        replace(reference)
        replace(query)
        if reference.view != 'reference' or query.view == 'reference':
            raise ReliabilityError('reference first and query second required')
        scores, counts, attempts, completions, failure = [], [], 0, 0, None
        for candidate in ('normal', 'anomalous'):
            try:
                encoded = self._runtime.encode(reference, query, candidate)
                if type(encoded) is not EncodedCandidate or (encoded.image_grid, encoded.image_tokens) != (
                        ((1,14,14),(1,14,14)),98):
                    raise ScoringFailure('tokens')
                if encoded.rendered_text != encoded.expanded_prefix + candidate + '<|im_end|>\n':
                    raise ScoringFailure('tokens')
                positions = answer_positions(encoded.input_ids, encoded.offsets,
                    expanded_prefix=encoded.expanded_prefix, answer=candidate, termination_id=encoded.termination_id)
                if encoded.input_ids[:positions[0]] != encoded.prefix_ids:
                    raise ScoringFailure('tokens')
                on_forward('attempt', candidate)
                attempts += 1
                logits = self._runtime.forward(encoded, logits_positions=tuple(i-1 for i in positions), use_cache=False)
                completions += 1
                on_forward('complete', candidate)
                scores.append(sequence_score(candidate, tuple(encoded.input_ids[i] for i in positions), positions, logits))
                counts.append(len(encoded.input_ids))
            except ScoringFailure as error:
                failure = error.code
            except ReliabilityError:
                failure = 'tokens'
            except Exception:
                failure = 'runtime'
            if failure is not None:
                break
        # Raise after leaving exception handlers so no external context is retained.
        if failure is not None:
            raise ScoringFailure(failure, attempts, completions) from None
        return ViewScore(scores[0], scores[1], normalize_scores(*scores), PROMPT_ID, MODEL_ID, REVISION,
                         reference.rgb_bytes_sha256, query.rgb_bytes_sha256, tuple(counts),
                         ((1,14,14),(1,14,14)),98,attempts,completions)

