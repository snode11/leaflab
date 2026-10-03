"""Model-free routes and the serial assistant worker's actual data workflow."""
from pathlib import Path

from .evidence import EvidenceError,_fields,_integer


class _LazyCollections:
    """Saved history and readiness do not depend on retained source assets."""
    def __init__(self,root,store):self.root=root;self.store=store;self.loaded=None
    def __getattr__(self,name):
        if self.loaded is None:
            from leaflab.assistant.collections import AssistantCollections
            self.loaded=AssistantCollections(self.root,self.store)
        return getattr(self.loaded,name)


def execute_assistant_job(records,collections,legacy_root,job_id,*,retrieval_factory=None,captioner=None):
    """Tests replace only the heavy boundary; storage/ranking/publication are real."""
    from leaflab.assistant.records import ERRORS
    try:
        job=records.start_job(job_id);request=job['request']
        records.progress(job_id,0,job['total'],'loading')
        if job['kind']=='describe':
            if captioner is None:
                from leaflab.assistant.understand import describe_image
                captioner=describe_image
            data=collections.read_image(request['item_id'])
            records.progress(job_id,0,1,'describing')
            result=captioner(data,legacy_root=Path(legacy_root))
        else:
            from leaflab.assistant.retrieval import RetrievalSession,rank_matches
            factory=retrieval_factory or RetrievalSession
            with factory(Path(legacy_root)) as session:
                identity=session.identity();cid=request['collection_id']
                index=records.latest_index(cid,identity)
                if index is None:
                    members=collections.items(cid);entries=[]
                    records.progress(job_id,0,len(members),'indexing')
                    for n,member in enumerate(members,1):
                        if records.get_job(job_id)['status']=='cancelled':return
                        vector=session.encode_image(collections.read_image(member['id']))
                        entries.append(dict(item_id=member['id'],image_sha256=member['image_sha256'],
                            group_id=member['group_id'],vector=vector))
                        records.progress(job_id,n,len(members),'indexing')
                    index=records.publish_index(cid,members,identity,entries)
                records.progress(job_id,0,1,'searching')
                excluded={}
                if 'query_text' in request:vector=session.encode_text(request['query_text'])
                else:
                    item=collections.get_item(request['image_id'])
                    vector=session.encode_image(collections.read_image(item['id']))
                    excluded=dict(exclude_ids=(item['id'],),exclude_hashes=(item['image_sha256'],),
                        exclude_groups=() if item['group_id'] is None else (item['group_id'],))
                matches=rank_matches(index['entries'],vector,limit=20,**excluded)
                result=dict(schema_version=1,kind='find',query=request,index_id=index['id'],
                    encoder_identity=identity,matches=matches)
        if records.get_job(job_id)['status']=='cancelled':return
        records.finish_job(job_id,result)
    except Exception as exc:
        code=getattr(exc,'code','runtime_failure')
        if code not in ERRORS:code='runtime_failure'
        if records.get_job(job_id)['status'] in ('queued','running'):records.fail_job(job_id,code)


def _run_assistant(workspace,quota,min_free,legacy_root,job_id):
    from leaflab.storage import Store
    from leaflab.assistant.collections import AssistantCollections
    from leaflab.assistant.records import AssistantRecords
    store=Store(Path(workspace),quota_bytes=quota,min_free_bytes=min_free)
    collections=AssistantCollections(Path(legacy_root),store)
    records=AssistantRecords(store,collections)
    execute_assistant_job(records,collections,Path(legacy_root),job_id)


class AssistantService:
    def __init__(self,store,legacy_root,controller,*,collections=None,records=None):
        from leaflab.assistant.records import AssistantRecords
        self.root=Path(legacy_root);self.controller=controller
        self.collections=collections or _LazyCollections(self.root,store)
        self.records=records or AssistantRecords(store,self.collections)
        controller.attach_assistant(self.records)

    def handle(self,method,path,query,body):
        from leaflab.assistant.exports import _private,export_saved
        parts=path.strip('/').split('/')[2:]
        mime='application/json'
        if method=='GET' and parts==['readiness']:
            _fields(query,())
            from leaflab.assistant.retrieval import retrieval_readiness
            from leaflab.assistant.understand import description_readiness
            return 200,dict(find=retrieval_readiness(self.root),describe=description_readiness(self.root)),mime
        if method=='GET' and parts==['collections']:
            _fields(query,());return 200,dict(collections=self.collections.list_collections()),mime
        if method=='GET' and len(parts)==3 and parts[0]=='collections' and parts[2]=='items':
            _fields(query,('offset','limit'))
            offset=_integer(query.get('offset','0'),0,2000);limit=_integer(query.get('limit','30'),1,100)
            items=self.collections.items(parts[1])
            return 200,dict(items=items[offset:offset+limit],total=len(items),offset=offset),mime
        if method=='GET' and len(parts) in (2,3) and parts[0]=='items':
            _fields(query,())
            if len(parts)==3 and parts[2]=='preview':return 200,self.collections.preview(parts[1]),'image/jpeg'
            if len(parts)==2:return 200,_private(self.collections.get_item(parts[1])),mime
        if method=='POST' and parts in (['find'],['describe']):
            _fields(query,());kind=parts[0]
            allowed=('command_id','collection_id','query_text','image_id') if kind=='find' else ('command_id','item_id')
            _fields(body,allowed,('command_id',))
            request={k:v for k,v in body.items() if k!='command_id'}
            return 201,_private(self.controller.submit_assistant(body['command_id'],kind,request)),mime
        if parts==['jobs'] and method=='GET':
            _fields(query,());return 200,dict(jobs=_private(self.records.list_jobs())),mime
        if len(parts)==2 and parts[0]=='jobs' and method=='GET':
            _fields(query,());return 200,_private(self.records.get_job(parts[1])),mime
        if len(parts)==3 and parts[0]=='jobs' and parts[2]=='cancel' and method=='POST':
            _fields(query,());_fields(body,())
            return 200,_private(self.controller.cancel_assistant(parts[1])),mime
        if parts==['saved']:
            _fields(query,())
            if method=='GET':return 200,dict(saved=_private(self.records.list_saved())),mime
            if method=='POST':
                _fields(body,('command_id','job_id','item_id','title'),('command_id','job_id'))
                return 201,_private(self.records.save(**body)),mime
        if len(parts)==2 and parts[0]=='saved' and method=='GET':
            _fields(query,());return 200,_private(self.records.get_saved(parts[1])),mime
        if len(parts)==3 and parts[0]=='saved' and parts[2]=='export' and method=='GET':
            _fields(query,('format','include_thumbnails'))
            fmt=query.get('format','html');include=query.get('include_thumbnails','0')
            if fmt not in ('html','json') or include not in ('0','1'):raise ValueError('Invalid export request.')
            saved=self.records.get_saved(parts[1]);thumbs=None
            if include=='1':
                items=saved['snapshot']['items']+[saved['snapshot']['item']] if saved['snapshot']['item'] else saved['snapshot']['items']
                thumbs={i['id']:self.collections.preview(i['id']) for i in items}
            return 200,export_saved(saved,format=fmt,thumbnails=thumbs),'text/html; charset=utf-8' if fmt=='html' else mime
        raise EvidenceError('Not found.',404)
