"""Durable data-only assistant jobs, complete indexes and immutable saved cards."""
import hashlib
import json
import math
import re
import uuid

from leaflab.inference.contracts import canonical
from leaflab.storage.errors import require, sanitized, StorageError
from leaflab.storage.store import identifier, text, now, DB_MARGIN

MAX_ITEMS=2000
MAX_INDEX=32*1024**2
FIND_RESERVATION=64*1024**2
DESCRIPTION_RESERVATION=1024**2
STATES=('queued','running','completed','failed','cancelled','interrupted')
PHASES=('queued','loading','indexing','searching','describing','finished')
ERRORS=('worker_failure','runtime_failure','invalid_image','identity_changed','unavailable',
        'deadline_exceeded','process_interrupted','cancelled','query_too_long','index_failure')
TABLES={
    'assistant_jobs': 'CREATE TABLE assistant_jobs (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,request_json TEXT NOT NULL,authority_json TEXT NOT NULL,status TEXT NOT NULL,done INTEGER NOT NULL,total INTEGER NOT NULL,phase TEXT NOT NULL,result_json TEXT,error TEXT,reserved_bytes INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)',
    'assistant_attempts': 'CREATE TABLE assistant_attempts (id TEXT PRIMARY KEY,job_id TEXT NOT NULL REFERENCES assistant_jobs(id),status TEXT NOT NULL,done INTEGER NOT NULL,total INTEGER NOT NULL,phase TEXT NOT NULL,error TEXT,created_at TEXT NOT NULL)',
    'assistant_indexes': 'CREATE TABLE assistant_indexes (id TEXT PRIMARY KEY,collection_id TEXT NOT NULL,membership_json TEXT NOT NULL,membership_sha256 TEXT NOT NULL,encoder_json TEXT NOT NULL,entries_json TEXT NOT NULL,created_at TEXT NOT NULL)',
    'assistant_saved': 'CREATE TABLE assistant_saved (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,job_id TEXT NOT NULL REFERENCES assistant_jobs(id),item_id TEXT,title TEXT NOT NULL,snapshot_json TEXT NOT NULL,created_at TEXT NOT NULL)',
}


def _json(value,maximum=1024**2):
    try:raw=canonical(value)
    except (RuntimeError,ValueError,TypeError) as exc:
        raise StorageError('Assistant records require finite JSON data.','integrity') from exc
    require(len(raw.encode())<=maximum,'Assistant record exceeds its size limit.','size_limit')
    return raw


def _parse(raw,maximum=1024**2):
    require(type(raw) is str and len(raw.encode())<=maximum,'Invalid assistant JSON size.','invalid_backup')
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'Duplicate assistant JSON key.','invalid_backup');result[key]=value
        return result
    value=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
    require(_json(value,maximum)==raw,'Assistant JSON is not canonical.','invalid_backup')
    return value


def _digest(value):
    return hashlib.sha256(_json(value,MAX_INDEX).encode()).hexdigest()


def _sha(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value),'Invalid assistant image digest.','integrity')


def _collection_id(value):
    require(type(value) is str,'Invalid collection identity.')
    if value!='source':
        require(value.startswith('case_'),'Invalid collection identity.')
        identifier(value[5:])


def _identity(identity):
    require(type(identity) is dict and bool(identity),'Encoder/runtime identity is required.','integrity')
    _json(identity,64*1024)


def _members(collection_id,membership):
    _collection_id(collection_id)
    require(type(membership) is list and 0<len(membership)<=MAX_ITEMS,'Use a bounded nonempty collection.','size_limit')
    ids=[]
    for row in membership:
        require(type(row) is dict and set(row)=={'id','image_sha256','group_id','collection_id'}
            and row['collection_id']==collection_id,'Index membership differs.','integrity')
        identifier(row['id']);_sha(row['image_sha256'])
        require(row['group_id'] is None or (type(row['group_id']) is str and 0<len(row['group_id'])<=512),
                'Invalid image group.','integrity')
        require((collection_id=='source')==(row['group_id'] is not None),'Source/user grouping differs.','integrity')
        ids.append(row['id'])
    require(ids==sorted(set(ids)),'Membership must have unique sorted IDs.','integrity')
    return membership


def _entries(membership,entries):
    require(type(entries) is list and len(entries)==len(membership),'Only a complete index may be published.','integrity')
    expected={r['id']:r for r in membership};seen=[]
    for row in entries:
        require(type(row) is dict and set(row)=={'item_id','image_sha256','group_id','vector'},'Invalid index entry.','integrity')
        member=expected.get(row['item_id'])
        require(member is not None and row['image_sha256']==member['image_sha256']
                and row['group_id']==member['group_id'],'Index image identity differs.','integrity')
        vector=row['vector']
        require(type(vector) is list and len(vector)==512 and all(type(x) in (int,float) and math.isfinite(x) for x in vector)
            and abs(sum(x*x for x in vector)-1)<=1e-5,'Index vectors must be finite normalized 512 values.','integrity')
        seen.append(row['item_id'])
    require(seen==sorted(expected),'Index ordering/membership differs.','integrity')
    _json(entries,MAX_INDEX)


def _request(kind,request):
    require(type(request) is dict and type(kind) is str and kind in ('find','describe'),'Invalid assistant request.')
    if kind=='describe':
        require(set(request)=={'item_id'},'Description requires exactly one image.')
        identifier(request['item_id'])
    else:
        require(set(request) in ({'collection_id','query_text'},{'collection_id','image_id'}),
            'Find requires text or an image, not both.')
        _collection_id(request['collection_id'])
        if 'query_text' in request:
            text(request['query_text'],2048,False)
            require(len(request['query_text'])<=512,'Search text exceeds 512 characters.','query_too_long')
        else:identifier(request['image_id'])
    _json(request)


def _authority(kind,request,collections):
    _request(kind,request)
    if kind=='describe': return {'item':collections.get_item(request['item_id'])}
    members=_members(request['collection_id'],collections.items(request['collection_id']))
    return dict(membership=members,query_item=collections.get_item(request['image_id']) if 'image_id' in request else None)


def _public(row):
    return dict(id=row['id'],command_id=row['command_id'],kind=row['kind'],status=row['status'],request=_parse(row['request_json']),
        done=row['done'],total=row['total'],phase=row['phase'],result=_parse(row['result_json']) if row['result_json'] is not None else None,
        error=row['error'],created_at=row['created_at'],updated_at=row['updated_at'])


def _index(row):
    return dict(id=row['id'],collection_id=row['collection_id'],membership=_parse(row['membership_json']),
        encoder_identity=_parse(row['encoder_json']),entries=_parse(row['entries_json'],MAX_INDEX))


def _index_id(collection_id,membership,identity,entries):
    return _digest(dict(collection_id=collection_id,membership=membership,encoder_identity=identity,entries=entries))[:32]


def _check_index(row):
    index=_index(row)
    _members(index['collection_id'],index['membership']);_identity(index['encoder_identity'])
    _entries(index['membership'],index['entries'])
    require(row['membership_sha256']==_digest(index['membership']) and index['id']==_index_id(
        index['collection_id'],index['membership'],index['encoder_identity'],index['entries']),
        'Published index digest differs.','integrity')
    return index


def _result(kind,request,authority,result,index=None):
    require(type(result) is dict and result.get('schema_version')==1 and result.get('kind')==kind,'Invalid assistant result.','integrity')
    if kind=='describe':
        require(set(result)=={'schema_version','kind','input_sha256','text','identity','completion_reason','elapsed_seconds','limitations'}
            and result['input_sha256']==authority['item']['image_sha256'],'Description identity differs.','integrity')
        text(result['text'],32768,False);_identity(result['identity'])
        require(result['completion_reason'] in ('eos','length','stop','max_new_tokens')
            and type(result['elapsed_seconds']) in (int,float) and math.isfinite(result['elapsed_seconds'])
            and result['elapsed_seconds']>=0 and type(result['limitations']) is list
            and all(type(x) is str for x in result['limitations']),'Invalid description outcome.','integrity')
    else:
        require(set(result)=={'schema_version','kind','query','index_id','encoder_identity','matches'}
            and result['query']==request and index is not None and result['index_id']==index['id']
            and result['encoder_identity']==index['encoder_identity'] and index['membership']==authority['membership'],
            'Search index/query authority differs.','integrity')
        matches=result['matches']
        require(type(matches) is list and len(matches)<=100,'Search matches exceed bounds.','size_limit')
        members={r['id']:r for r in index['membership']};seen=set();previous=None
        query=authority['query_item']
        for rank,row in enumerate(matches,1):
            require(type(row) is dict and set(row)=={'item_id','image_sha256','group_id','rank','similarity'},
                'Invalid ranked match.','integrity')
            member=members.get(row['item_id'])
            score=row['similarity']
            require(member is not None and row['item_id'] not in seen and type(row['rank']) is int and row['rank']==rank
                and type(score) in (int,float) and math.isfinite(score) and -1.00001<=score<=1.00001
                and all(row[k]==member[k] for k in ('image_sha256','group_id')),'Search match authority differs.','integrity')
            if query is not None:
                require(row['item_id']!=query['id'] and row['image_sha256']!=query['image_sha256']
                    and (query['group_id'] is None or row['group_id']!=query['group_id']),
                    'Related search includes query/duplicate/group.','integrity')
            order=(-score,row['item_id'])
            require(previous is None or previous<=order,'Search order is not deterministic.','integrity')
            seen.add(row['item_id']);previous=order
    return _json(result)


def _event(c,job_id,status,done,total,phase,error=None):
    c.execute('INSERT INTO assistant_attempts VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,job_id,status,done,total,phase,error,now()))


def interrupt_assistant(connection):
    rows=connection.execute("SELECT * FROM assistant_jobs WHERE status IN ('queued','running')").fetchall()
    for row in rows:
        connection.execute("UPDATE assistant_jobs SET status='interrupted',phase='finished',error='process_interrupted',reserved_bytes=0,updated_at=? WHERE id=?",(now(),row['id']))
        _event(connection,row['id'],'interrupted',row['done'],row['total'],'finished','process_interrupted')
    return len(rows)


class AssistantRecords:
    @sanitized
    def __init__(self,store,collections):
        self.store,self.collections=store,collections
        with store._mutation() as c:
            for name,sql in TABLES.items():
                row=c.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()
                if row is None:c.execute(sql)
                else:require(row['sql']==sql,'Assistant storage schema conflicts.','schema_error')

    def _read(self,sql,args=()):
        c=self.store.connect()
        try:return c.execute(sql,args).fetchall()
        finally:c.close()

    def _job(self,c,job_id):
        identifier(job_id)
        row=c.execute('SELECT * FROM assistant_jobs WHERE id=?',(job_id,)).fetchone()
        require(row is not None,'Assistant job was not found.','not_found')
        return row

    @sanitized
    def enqueue(self,command_id,kind,request):
        require(type(command_id) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}',command_id),'Invalid command identity.')
        _request(kind,request);raw=_json(request)
        with self.store._mutation(None) as c:
            existing=c.execute('SELECT * FROM assistant_jobs WHERE command_id=?',(command_id,)).fetchone()
            if existing:
                require(existing['kind']==kind and existing['request_json']==raw,'Command conflicts with an existing request.','conflict')
                return _public(existing)
            authority=_authority(kind,request,self.collections)
            reserve=FIND_RESERVATION if kind=='find' else DESCRIPTION_RESERVATION
            self.store._capacity(c,reserve+DB_MARGIN)
            stamp=now();job_id=uuid.uuid4().hex
            total=len(authority['membership']) if kind=='find' else 1
            c.execute('INSERT INTO assistant_jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (job_id,command_id,kind,raw,_json(authority),'queued',0,total,'queued',None,None,reserve,stamp,stamp))
            _event(c,job_id,'queued',0,total,'queued')
            return _public(self._job(c,job_id))

    @sanitized
    def get_job(self,job_id):
        identifier(job_id)
        rows=self._read('SELECT * FROM assistant_jobs WHERE id=?',(job_id,))
        require(rows,'Assistant job was not found.','not_found')
        return _public(rows[0])

    @sanitized
    def list_jobs(self):
        return [_public(r) for r in self._read('SELECT * FROM assistant_jobs ORDER BY rowid')]

    @sanitized
    def start_job(self,job_id):
        with self.store._mutation(None) as c:
            row=self._job(c,job_id)
            require(row['status']=='queued','Assistant job is not queued.','conflict')
            require(_authority(row['kind'],_parse(row['request_json']),self.collections)==_parse(row['authority_json']),
                'Assistant input changed before execution.','identity_changed')
            c.execute("UPDATE assistant_jobs SET status='running',phase='loading',updated_at=? WHERE id=?",(now(),job_id))
            _event(c,job_id,'running',row['done'],row['total'],'loading')
        return self.get_job(job_id)

    @sanitized
    def progress(self,job_id,done,total,phase):
        require(type(done) is int and type(total) is int and 0<=done<=total<=MAX_ITEMS+1
            and type(phase) is str and phase in ('loading','indexing','searching','describing'), 'Invalid job progress.')
        with self.store._mutation(None) as c:
            row=self._job(c,job_id)
            require(row['status']=='running','Assistant job is not running.','conflict')
            require(phase!=row['phase'] or (total==row['total'] and done>=row['done']),
                'Job progress regressed.','conflict')
            c.execute('UPDATE assistant_jobs SET done=?,total=?,phase=?,updated_at=? WHERE id=?',(done,total,phase,now(),job_id))
            _event(c,job_id,'running',done,total,phase)
        return self.get_job(job_id)

    @sanitized
    def finish_job(self,job_id,result):
        with self.store._mutation(None) as c:
            row=self._job(c,job_id)
            require(row['status']=='running','Assistant job is not running.','conflict')
            request=_parse(row['request_json']);authority=_parse(row['authority_json'])
            require(_authority(row['kind'],request,self.collections)==authority,'Assistant inputs changed.','identity_changed')
            index=None
            if row['kind']=='find':
                require(type(result) is dict and type(result.get('index_id')) is str,'Search index is missing.','integrity')
                stored=c.execute('SELECT * FROM assistant_indexes WHERE id=?',(result['index_id'],)).fetchone()
                require(stored is not None,'Search index was not published.','integrity')
                index=_check_index(stored)
            raw=_result(row['kind'],request,authority,result,index)
            c.execute("UPDATE assistant_jobs SET status='completed',phase='finished',done=total,result_json=?,error=NULL,reserved_bytes=0,updated_at=? WHERE id=?",(raw,now(),job_id))
            _event(c,job_id,'completed',row['total'],row['total'],'finished')
        return self.get_job(job_id)

    def _terminal(self,job_id,status,reason):
        with self.store._mutation(None) as c:
            row=self._job(c,job_id)
            if row['status']==status and row['error']==reason:return _public(row)
            require(row['status'] in ('queued','running'),'Assistant job is already terminal.','conflict')
            c.execute('UPDATE assistant_jobs SET status=?,phase=?,error=?,reserved_bytes=0,updated_at=? WHERE id=?',
                (status,'finished',reason,now(),job_id))
            _event(c,job_id,status,row['done'],row['total'],'finished',reason)
        return self.get_job(job_id)

    @sanitized
    def fail_job(self,job_id,reason):
        require(type(reason) is str and reason in ERRORS,'Use an admitted failure code.')
        return self._terminal(job_id,'interrupted' if reason=='process_interrupted' else 'failed',reason)

    @sanitized
    def cancel_job(self,job_id):
        return self._terminal(job_id,'cancelled','cancelled')

    @sanitized
    def recover_jobs(self):
        with self.store._mutation(None) as c:return interrupt_assistant(c)

    @sanitized
    def latest_index(self,collection_id,encoder_identity):
        _identity(encoder_identity)
        current=_members(collection_id,self.collections.items(collection_id))
        for row in reversed(self._read('SELECT * FROM assistant_indexes WHERE collection_id=? ORDER BY rowid',(collection_id,))):
            index=_check_index(row)
            if index['membership']==current and index['encoder_identity']==encoder_identity:return index
        return None

    @sanitized
    def publish_index(self,collection_id,membership,encoder_identity,entries):
        _members(collection_id,membership);_identity(encoder_identity);_entries(membership,entries)
        require(membership==self.collections.items(collection_id),'Index membership changed.','identity_changed')
        index_id=_index_id(collection_id,membership,encoder_identity,entries)
        with self.store._mutation(None) as c:
            require(membership==self.collections.items(collection_id),'Index membership changed.','identity_changed')
            row=c.execute('SELECT * FROM assistant_indexes WHERE id=?',(index_id,)).fetchone()
            if row is not None:return _check_index(row)
            raw=_json(entries,MAX_INDEX)
            # Account for SQLite pages/WAL; reserved work is already counted separately.
            self.store._capacity(c,len(raw.encode())*3+DB_MARGIN)
            c.execute('INSERT INTO assistant_indexes VALUES(?,?,?,?,?,?,?)',(index_id,collection_id,
                _json(membership),_digest(membership),_json(encoder_identity),raw,now()))
            return _index(c.execute('SELECT * FROM assistant_indexes WHERE id=?',(index_id,)).fetchone())

    @sanitized
    def save(self,command_id,job_id,item_id=None,title=''):
        require(type(command_id) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}',command_id),'Invalid save command.')
        text(title,512)
        if item_id is not None:identifier(item_id)
        with self.store._mutation(None) as c:
            existing=c.execute('SELECT * FROM assistant_saved WHERE command_id=?',(command_id,)).fetchone()
            if existing:
                require(existing['job_id']==job_id and existing['item_id']==item_id and existing['title']==title,
                    'Save command conflicts.','conflict')
                return self._saved(existing)
            row=self._job(c,job_id);require(row['status']=='completed','Only completed evidence may be saved.','conflict')
            result=_parse(row['result_json']);authority=_parse(row['authority_json'])
            item=None
            if row['kind']=='describe':
                item=authority['item']
                require(item_id is None or item_id==item['id'],'Saved image differs from description.','conflict')
            elif item_id is not None:
                allowed={m['item_id'] for m in result['matches']}
                require(item_id in allowed,'Saved image is outside the search result.','conflict')
                item=self.collections.get_item(item_id)
                match=next(m for m in result['matches'] if m['item_id']==item_id)
                require(item['image_sha256']==match['image_sha256'],'Saved image content changed.','identity_changed')
            items=[self.collections.get_item(m['item_id']) for m in result.get('matches',[])]
            require(all(i['image_sha256']==m['image_sha256'] for i,m in zip(items,result.get('matches',[]))),
                'Search images changed before save.','identity_changed')
            snapshot=dict(result=result,item=item,items=items,input=authority)
            raw=_json(snapshot);self.store._capacity(c,len(raw.encode())*3+DB_MARGIN)
            saved_id=uuid.uuid4().hex
            c.execute('INSERT INTO assistant_saved VALUES(?,?,?,?,?,?,?)',(saved_id,command_id,job_id,item_id,title,raw,now()))
            return self._saved(c.execute('SELECT * FROM assistant_saved WHERE id=?',(saved_id,)).fetchone())

    def _saved(self,row):
        return dict(id=row['id'],title=row['title'],created_at=row['created_at'],job_id=row['job_id'],
            item_id=row['item_id'],snapshot=_parse(row['snapshot_json']))

    @sanitized
    def list_saved(self):
        return [self._saved(r) for r in self._read('SELECT * FROM assistant_saved ORDER BY rowid')]

    @sanitized
    def get_saved(self,saved_id):
        identifier(saved_id);rows=self._read('SELECT * FROM assistant_saved WHERE id=?',(saved_id,))
        require(rows,'Saved card was not found.','not_found')
        return self._saved(rows[0])


def validate_assistant(connection):
    """Validate restored data against fixed schemas; no live assets or models read."""
    indexes={}
    for row in connection.execute('SELECT * FROM assistant_indexes'):
        identifier(row['id']);indexes[row['id']]=_check_index(row)
    jobs={}
    for row in connection.execute('SELECT * FROM assistant_jobs'):
        identifier(row['id'])
        require(re.fullmatch('[A-Za-z0-9_-]{1,128}',row['command_id']) and row['status'] in STATES
            and row['phase'] in PHASES and type(row['done']) is int and type(row['total']) is int
            and 0<=row['done']<=row['total']<=MAX_ITEMS+1,'Invalid assistant job.','invalid_backup')
        request=_parse(row['request_json']);_request(row['kind'],request)
        authority=_parse(row['authority_json'])
        if row['kind']=='find':
            require(set(authority)=={'membership','query_item'},'Invalid find authority.','invalid_backup')
            _members(request['collection_id'],authority['membership'])
            require((authority['query_item'] is None)==('query_text' in request),'Invalid query authority.','invalid_backup')
            if authority['query_item'] is not None:
                require(authority['query_item']['id']==request['image_id'],'Query image identity differs.','invalid_backup')
                _sha(authority['query_item']['image_sha256'])
        else:
            require(set(authority)=={'item'} and authority['item']['id']==request['item_id'],
                'Invalid description authority.','invalid_backup');_sha(authority['item']['image_sha256'])
        reserve=FIND_RESERVATION if row['kind']=='find' else DESCRIPTION_RESERVATION
        require(row['reserved_bytes']==(reserve if row['status'] in ('queued','running') else 0)
                and (row['phase']=='finished')==(row['status'] in ('completed','failed','cancelled','interrupted')),
                'Invalid assistant reservation/state.','invalid_backup')
        if row['status']=='completed':
            result=_parse(row['result_json'])
            _result(row['kind'],request,authority,result,indexes.get(result.get('index_id')))
            require(row['error'] is None and row['done']==row['total'],'Invalid completed job.','invalid_backup')
        else:
            require(row['result_json'] is None and (row['error'] in ERRORS if row['status'] in ('failed','cancelled','interrupted')
                else row['error'] is None),'Invalid assistant failure.','invalid_backup')
        jobs[row['id']]=row
    histories={}
    for row in connection.execute('SELECT * FROM assistant_attempts ORDER BY rowid'):
        identifier(row['id']);require(row['job_id'] in jobs and row['status'] in STATES and row['phase'] in PHASES
            and type(row['done']) is int and type(row['total']) is int and 0<=row['done']<=row['total']<=MAX_ITEMS+1
            and (row['error'] is None or row['error'] in ERRORS),'Invalid assistant attempt history.','invalid_backup')
        previous=histories.get(row['job_id'])
        require(previous is None or previous['status'] in ('queued','running'),'Attempt after terminal outcome.','invalid_backup')
        histories[row['job_id']]=row
    for job_id,row in jobs.items():
        last=histories.get(job_id)
        require(last is not None and all(last[k]==row[k] for k in ('status','done','total','phase','error')),
            'Assistant history does not match current state.','invalid_backup')
    for row in connection.execute('SELECT * FROM assistant_saved'):
        identifier(row['id']);text(row['title'],512)
        require(re.fullmatch('[A-Za-z0-9_-]{1,128}',row['command_id']) and row['job_id'] in jobs
            and jobs[row['job_id']]['status']=='completed','Invalid saved card.','invalid_backup')
        snapshot=_parse(row['snapshot_json'])
        require(type(snapshot) is dict and set(snapshot)=={'result','item','items','input'}
            and snapshot['result']==_parse(jobs[row['job_id']]['result_json'])
            and snapshot['input']==_parse(jobs[row['job_id']]['authority_json']),
            'Saved result/input binding differs.','invalid_backup')
        result=snapshot['result']
        if result['kind']=='describe':
            require(snapshot['item']==snapshot['input']['item'] and snapshot['items']==[]
                and row['item_id'] in (None,snapshot['item']['id']),'Saved description differs.','invalid_backup')
        else:
            require(type(snapshot['items']) is list and len(snapshot['items'])==len(result['matches'])
                and all(i['id']==m['item_id'] and i['image_sha256']==m['image_sha256'] and i['group_id']==m['group_id']
                        for i,m in zip(snapshot['items'],result['matches'])),'Saved search membership differs.','invalid_backup')
            if row['item_id'] is not None:
                require(snapshot['item'] in snapshot['items'] and snapshot['item']['id']==row['item_id'],
                    'Saved selected image differs.','invalid_backup')
            else:require(snapshot['item'] is None,'Unexpected selected image.','invalid_backup')
