"""SQLite human history and bounded investigations, separate from scientific truth."""
import json
import math
import re
import uuid

from leaflab.inference.contracts import LABELS, PredictionResult, canonical
from leaflab.storage.errors import StorageError, require, sanitized
from leaflab.storage.store import now, identifier, text

RESERVATION=1024**2
STATES=('queued','running','completed','failed','interrupted')
ERRORS=('runtime_failure','invalid_image','identity_changed','cancelled','process_interrupted','worker_failure')
TABLES={
 'evidence_notes': 'CREATE TABLE evidence_notes (id TEXT PRIMARY KEY,item_id TEXT NOT NULL,snapshot_json TEXT NOT NULL,note TEXT NOT NULL,created_at TEXT NOT NULL)',
 'evidence_reviews': 'CREATE TABLE evidence_reviews (id TEXT PRIMARY KEY,item_id TEXT NOT NULL,snapshot_json TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL)',
 'evidence_practice': 'CREATE TABLE evidence_practice (id TEXT PRIMARY KEY,item_id TEXT NOT NULL,snapshot_json TEXT NOT NULL,created_at TEXT NOT NULL)',
 'evidence_answers': 'CREATE TABLE evidence_answers (practice_id TEXT PRIMARY KEY REFERENCES evidence_practice(id),guess TEXT,unsure INTEGER NOT NULL,created_at TEXT NOT NULL)',
 'evidence_runs': 'CREATE TABLE evidence_runs (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,item_id TEXT NOT NULL,model_id TEXT NOT NULL,box_json TEXT,include_references INTEGER NOT NULL,investigation_id TEXT NOT NULL,ordinal INTEGER NOT NULL,input_sha256 TEXT NOT NULL,snapshot_json TEXT NOT NULL,status TEXT NOT NULL,result_json TEXT,error TEXT,reserved_bytes INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(investigation_id,ordinal))',
 'evidence_events': 'CREATE TABLE evidence_events (id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES evidence_runs(id),status TEXT NOT NULL,error TEXT,created_at TEXT NOT NULL)',
}


def box_value(box):
    if box is None:
        return None
    require(type(box) in (list,tuple) and len(box)==4 and all(type(x) in (int,float)
        and math.isfinite(x) for x in box) and 0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1,
        'Use a normalized nonempty crop box.')
    return list(box)


def sha(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value),'Invalid evidence content identity.','integrity')


def checked_result(run,result):
    require(type(result) is dict,'Invalid investigation result.','integrity')
    raw=canonical(result)
    require(len(raw.encode())<=512*1024,'Investigation result is too large.','size_limit')
    require(result.get('schema_version')==1 and result.get('model')==run['model_id']
            and result.get('input_sha256')==run['input_sha256'],'Investigation identity changed.','integrity')
    view=result.get('view',{})
    expected=run['box']
    require(type(view) is dict,'Invalid investigation view.','integrity')
    if expected is None:
        require(view.get('kind')=='original' and view.get('box') in ([0,0,1,1],None),
                'Investigation view differs.','integrity')
    else:
        require(view.get('kind')=='crop' and view.get('box')==expected,'Investigation view differs.','integrity')
    for key in ('pixel_sha256','encoded_sha256'): sha(view.get(key))
    require(all(type(view.get(k)) is int and view[k]>0 for k in ('width','height')),
            'Invalid view dimensions.','integrity')
    pred=result.get('prediction',{})
    require(type(pred) is dict and pred.get('labels')==list(LABELS)
            and pred.get('model')==run['model_id'] and pred.get('image_sha256')==view['encoded_sha256'],
            'Prediction identity differs from the analyzed view.','integrity')
    try:
        PredictionResult(pred['model'],pred['image_sha256'],pred['status'],
            tuple(pred['probabilities']) if pred.get('probabilities') is not None else None,
            pred.get('predicted_label'),canonical(pred['identity']) if pred.get('identity') is not None else None,
            pred.get('error'))
    except (KeyError,TypeError,ValueError,RuntimeError) as exc:
        raise StorageError('Invalid investigation prediction.','integrity') from exc
    refs=result.get('references')
    require(type(refs) is dict and refs.get('status') in ('available','unavailable','disabled','reuse_original')
            and type(refs.get('cards')) is list and len(refs['cards'])<=4,'Invalid reference evidence.','integrity')
    return raw


def check_crop_references(original,run):
    refs=run['result']['references']
    base=original['result']['references']
    require(all(refs.get(key)==base.get(key) for key in ('status','cards','identity','limitations'))
        and refs.get('origin_run_id')==original['id'] and refs.get('reference_view')=='original'
        and refs.get('original_input_sha256')==original['input_sha256'],
        'Crop references must preserve the original evidence.','integrity')


def unpack(row):
    out=dict(row)
    out['box']=json.loads(out.pop('box_json')) if out['box_json'] is not None else None
    out['include_references']=bool(out['include_references'])
    out['result']=json.loads(out.pop('result_json')) if out['result_json'] is not None else None
    out.pop('snapshot_json');out.pop('reserved_bytes')
    return out


def event(connection,run_id,status,error=None):
    connection.execute('INSERT INTO evidence_events VALUES(?,?,?,?,?)',(uuid.uuid4().hex,run_id,status,error,now()))


def interrupt_evidence(connection):
    """Restore/startup recovery: retain attempts; never requeue automatically."""
    rows=connection.execute("SELECT id FROM evidence_runs WHERE status IN ('queued','running')").fetchall()
    for row in rows:
        connection.execute("UPDATE evidence_runs SET status='interrupted',error='process_interrupted',reserved_bytes=0,updated_at=? WHERE id=?",(now(),row['id']))
        event(connection,row['id'],'interrupted','process_interrupted')
    return len(rows)


class EvidencePersistence:
    @sanitized
    def __init__(self,store,collection):
        self.store,self.collection=store,collection
        with store._mutation() as connection:
            for name,sql in TABLES.items():
                existing=connection.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()
                if existing is None: connection.execute(sql)
                else: require(existing['sql']==sql,'Evidence schema conflicts.','schema_error')

    def _read(self,sql,args=()):
        connection=self.store.connect()
        try: return connection.execute(sql,args).fetchall()
        finally: connection.close()

    def _snapshot(self,item_id):
        return canonical(self.collection.get_item(item_id))

    @sanitized
    def add_note(self,item_id,note):
        text(note,8192,False)
        record=dict(id=uuid.uuid4().hex,item_id=item_id,note=note,created_at=now())
        snapshot=self._snapshot(item_id)
        with self.store._mutation() as c:
            c.execute('INSERT INTO evidence_notes VALUES(?,?,?,?,?)',
                      (record['id'],item_id,snapshot,note,record['created_at']))
        return record

    @sanitized
    def add_review(self,item_id,status):
        require(type(status) is str and status in ('pending','reviewed','needs_expert'),'Invalid review status.')
        snapshot=self._snapshot(item_id)
        record=dict(id=uuid.uuid4().hex,item_id=item_id,status=status,created_at=now())
        with self.store._mutation() as c:
            c.execute('INSERT INTO evidence_reviews VALUES(?,?,?,?,?)',
                      (record['id'],item_id,snapshot,status,record['created_at']))
        return record

    @sanitized
    def history(self,item_id):
        identifier(item_id)
        notes=[dict(r) for r in self._read('SELECT id,item_id,note,created_at FROM evidence_notes WHERE item_id=? ORDER BY rowid',(item_id,))]
        reviews=[dict(r) for r in self._read('SELECT id,item_id,status,created_at FROM evidence_reviews WHERE item_id=? ORDER BY rowid',(item_id,))]
        return dict(notes=notes,reviews=reviews,runs=self.list_runs(item_id),
                    review_status=reviews[-1]['status'] if reviews else 'pending')

    @sanitized
    def review_statuses(self):
        return {r['item_id']:r['status'] for r in self._read(
            'SELECT item_id,status FROM evidence_reviews ORDER BY rowid')}

    @sanitized
    def create_practice(self,item_id=None):
        if item_id is None:
            eligible=[]
            offset=0
            while True:
                page=self.collection.list_items(offset=offset,limit=100)
                eligible.extend(r for r in page['items'] if r['dataset_label'] in LABELS)
                offset+=100
                if offset>=page['total']: break
            require(eligible,'No labeled practice images are available.','not_found')
            used={r['item_id'] for r in self._read('SELECT item_id FROM evidence_practice')}
            item_id=next((r['id'] for r in eligible if r['id'] not in used),eligible[0]['id'])
        snapshot=self._snapshot(item_id)
        require(json.loads(snapshot)['dataset_label'] in LABELS,'This image has no dataset label for practice.')
        record=dict(id=uuid.uuid4().hex,item_id=item_id,created_at=now(),answered=False)
        with self.store._mutation() as c:
            c.execute('INSERT INTO evidence_practice VALUES(?,?,?,?)',(record['id'],item_id,snapshot,record['created_at']))
        # Deliberate allowlist: never serialize the concealed snapshot here.
        return record

    @sanitized
    def answer_practice(self,practice_id,guess=None,unsure=False):
        identifier(practice_id)
        require(type(unsure) is bool and ((unsure and guess is None) or
            (not unsure and type(guess) is str and guess in LABELS)), 'Choose a label or unsure.')
        with self.store._mutation() as c:
            practice=c.execute('SELECT * FROM evidence_practice WHERE id=?',(practice_id,)).fetchone()
            require(practice is not None,'Practice challenge was not found.','not_found')
            answer=c.execute('SELECT * FROM evidence_answers WHERE practice_id=?',(practice_id,)).fetchone()
            if answer:
                require(answer['guess']==guess and bool(answer['unsure'])==unsure,'Practice answer is immutable.','conflict')
            else:
                c.execute('INSERT INTO evidence_answers VALUES(?,?,?,?)',(practice_id,guess,int(unsure),now()))
        # Transaction is committed before any label/prediction is returned.
        return next(r for r in self.practice_history() if r['id']==practice_id)

    @sanitized
    def practice_history(self):
        rows=self._read('SELECT p.*,a.guess,a.unsure,a.created_at AS answered_at FROM evidence_practice p LEFT JOIN evidence_answers a ON a.practice_id=p.id ORDER BY p.rowid')
        result=[]
        for row in rows:
            record=dict(id=row['id'],item_id=row['item_id'],created_at=row['created_at'],answered=row['answered_at'] is not None)
            if record['answered']:
                snap=json.loads(row['snapshot_json'])
                record.update(guess=row['guess'],unsure=bool(row['unsure']),answered_at=row['answered_at'],
                    reveal=dict(id=row['item_id'],label_id=snap['dataset_label'],dataset_label=snap['dataset_label'],
                        predictions=snap['predictions'],provenance=snap['provenance'],
                        caveat='Dataset label, not an independently verified diagnosis.'))
            result.append(record)
        return result

    @sanitized
    def create_run(self,*,command_id,item_id,model_id,box=None,investigation_id=None,include_references=True):
        require(type(command_id) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}',command_id)
                and type(model_id) is str and model_id in ('compact','dino') and include_references is True,
                'Invalid investigation request.')
        box=box_value(box)
        require((box is None and investigation_id is None) or (box is not None and investigation_id is not None),
                'Crops require an existing completed original investigation.')
        snapshot=self._snapshot(item_id)
        input_sha=json.loads(snapshot)['image_sha256']
        with self.store._mutation(RESERVATION) as c:
            existing=c.execute('SELECT * FROM evidence_runs WHERE command_id=?',(command_id,)).fetchone()
            if existing:
                out=unpack(existing)
                require(out['item_id']==item_id and out['model_id']==model_id and out['box']==box
                    and out['input_sha256']==input_sha and (box is None or out['investigation_id']==investigation_id),
                    'Command identity conflicts.','conflict')
                return out
            ordinal=0
            if box is not None:
                identifier(investigation_id)
                original=c.execute('SELECT * FROM evidence_runs WHERE investigation_id=? AND ordinal=0',(investigation_id,)).fetchone()
                require(original is not None and original['status']=='completed' and original['item_id']==item_id
                    and original['model_id']==model_id and original['input_sha256']==input_sha,
                    'Crop does not match a completed original.','conflict')
                ordinal=c.execute('SELECT COUNT(*) FROM evidence_runs WHERE investigation_id=?',(investigation_id,)).fetchone()[0]
                require(ordinal<=2,'At most two crop attempts are allowed.','crop_limit')
            run_id=uuid.uuid4().hex
            stamp=now()
            c.execute('INSERT INTO evidence_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (run_id,command_id,item_id,model_id,canonical(box) if box is not None else None,1,
                 investigation_id or uuid.uuid4().hex,ordinal,input_sha,snapshot,'queued',None,None,RESERVATION,stamp,stamp))
            event(c,run_id,'queued')
            return unpack(c.execute('SELECT * FROM evidence_runs WHERE id=?',(run_id,)).fetchone())

    @sanitized
    def get_run(self,run_id):
        identifier(run_id)
        rows=self._read('SELECT * FROM evidence_runs WHERE id=?',(run_id,))
        require(rows,'Investigation was not found.','not_found')
        return unpack(rows[0])

    @sanitized
    def list_runs(self,item_id=None):
        if item_id is not None: identifier(item_id)
        return [unpack(r) for r in self._read('SELECT * FROM evidence_runs'+
            (' WHERE item_id=?' if item_id is not None else '')+' ORDER BY rowid',
            (item_id,) if item_id is not None else ())]

    @sanitized
    def start_run(self,run_id):
        identifier(run_id)
        with self.store._mutation(None) as c:
            row=c.execute('SELECT * FROM evidence_runs WHERE id=?',(run_id,)).fetchone()
            require(row is not None and row['status']=='queued','Run is not queued.','conflict')
            c.execute("UPDATE evidence_runs SET status='running',updated_at=? WHERE id=?",(now(),run_id))
            event(c,run_id,'running')
        return self.get_run(run_id)

    @sanitized
    def finish_run(self,run_id,result):
        identifier(run_id)
        with self.store._mutation(None) as c:
            row=c.execute('SELECT * FROM evidence_runs WHERE id=?',(run_id,)).fetchone()
            require(row is not None and row['status']=='running','Run is not running.','conflict')
            raw=checked_result(unpack(row),result)
            if row['ordinal']:
                original=c.execute('SELECT * FROM evidence_runs WHERE investigation_id=? AND ordinal=0',(row['investigation_id'],)).fetchone()
                check_crop_references(unpack(original),dict(unpack(row),result=result))
            c.execute("UPDATE evidence_runs SET status='completed',result_json=?,reserved_bytes=0,updated_at=? WHERE id=?",(raw,now(),run_id))
            event(c,run_id,'completed')
        return self.get_run(run_id)

    @sanitized
    def fail_run(self,run_id,error):
        identifier(run_id)
        require(type(error) is str and error in ERRORS,'Use a closed failure code.')
        state='interrupted' if error=='process_interrupted' else 'failed'
        with self.store._mutation(None) as c:
            row=c.execute('SELECT status FROM evidence_runs WHERE id=?',(run_id,)).fetchone()
            require(row is not None and row['status'] in ('queued','running'),'Run is already terminal.','conflict')
            c.execute('UPDATE evidence_runs SET status=?,error=?,reserved_bytes=0,updated_at=? WHERE id=?',(state,error,now(),run_id))
            event(c,run_id,state,error)
        return self.get_run(run_id)

    @sanitized
    def recover_runs(self):
        with self.store._mutation(None) as c:
            return interrupt_evidence(c)


def validate_evidence(connection):
    """Trusted backup hook; restored histories remain data, never executable requests."""
    from leaflab.storage.validation import strict_json
    for table in ('evidence_notes','evidence_reviews','evidence_practice','evidence_runs'):
        for row in connection.execute('SELECT * FROM '+table):
            identifier(row['id']);identifier(row['item_id'])
            snap=strict_json(row['snapshot_json'])
            require(type(snap) is dict and snap.get('id')==row['item_id']
                and snap.get('dataset_label') in (*LABELS,None),'Invalid saved evidence authority.','invalid_backup')
            sha(snap.get('image_sha256'))
            if table=='evidence_notes': text(row['note'],8192,False)
            if table=='evidence_reviews':
                require(row['status'] in ('pending','reviewed','needs_expert'),'Invalid review status.','invalid_backup')
    for row in connection.execute('SELECT * FROM evidence_answers'):
        identifier(row['practice_id'])
        require(row['unsure'] in (0,1) and ((row['unsure']==1 and row['guess'] is None) or
            (row['unsure']==0 and row['guess'] in LABELS)),'Invalid practice answer.','invalid_backup')
    runs={r['id']:r for r in connection.execute('SELECT * FROM evidence_runs')}
    groups={}
    for row in runs.values():
        run=unpack(row);identifier(run['investigation_id']);sha(run['input_sha256'])
        require(re.fullmatch('[A-Za-z0-9_-]{1,128}',row['command_id']) and run['model_id'] in ('compact','dino')
            and row['include_references']==1 and run['status'] in STATES and type(row['ordinal']) is int
            and 0<=row['ordinal']<=2 and row['input_sha256']==strict_json(row['snapshot_json'])['image_sha256'],
            'Invalid investigation authority.','invalid_backup')
        require(box_value(run['box'])==run['box'] and ((row['ordinal']==0)==(run['box'] is None)),
            'Invalid crop history.','invalid_backup')
        require(row['reserved_bytes']==(RESERVATION if run['status'] in ('queued','running') else 0),
            'Invalid investigation reservation.','invalid_backup')
        if run['status']=='completed':
            require(row['error'] is None and checked_result(run,run['result'])==row['result_json'],
                    'Invalid completed investigation.','invalid_backup')
        else:
            require(row['result_json'] is None and (row['error'] in ERRORS if run['status'] in ('failed','interrupted')
                    else row['error'] is None),'Invalid investigation outcome.','invalid_backup')
        groups.setdefault(run['investigation_id'],[]).append(run)
    for group in groups.values():
        group.sort(key=lambda r:r['ordinal'])
        require([r['ordinal'] for r in group]==list(range(len(group))) and len(group)<=3,
                'Invalid investigation attempt sequence.','invalid_backup')
        original=group[0]
        require(len(group)==1 or original['status']=='completed','Crop without completed original.','invalid_backup')
        require(all(all(r[k]==original[k] for k in ('item_id','model_id','input_sha256')) for r in group),
                'Mixed investigation identities.','invalid_backup')
        for run in group[1:]:
            if run['status']=='completed': check_crop_references(original,run)
    for row in connection.execute('SELECT * FROM evidence_events'):
        identifier(row['id'])
        require(row['run_id'] in runs and row['status'] in STATES and (row['error'] is None or row['error'] in ERRORS),
                'Invalid investigation event.','invalid_backup')
