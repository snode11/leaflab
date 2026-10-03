"""Separate source and user collections, using existing admitted byte readers."""
from leaflab.evidence.collection import EvidenceCollection
from leaflab.storage.errors import require, sanitized
from leaflab.storage.store import identifier


class AssistantCollections:
    def __init__(self,legacy_root,store):
        self.store=store
        self.evidence=EvidenceCollection(legacy_root,store)

    def _public(self,item):
        source=item['source']!='saved_case'
        case_id=None
        if not source:
            identity=self.evidence.query_identity(item['id'])
            c=self.store.connect()
            try:
                row=c.execute('SELECT case_id FROM images WHERE id=?',(identity['query_image_id'],)).fetchone()
                require(row is not None,'Saved image no longer exists.','not_found')
                case_id=row['case_id']
            finally:c.close()
        return dict(id=item['id'],image_sha256=item['image_sha256'],group_id=item['group_id'],
            collection_id='source' if source else 'case_'+case_id,case_id=case_id,
            source=item['source'],split=item['split'],preview_url='/api/assistant/items/'+item['id']+'/preview',
            provenance=item['provenance'])

    def _rows(self):
        source=[];offset=0
        while True:
            page=self.evidence.list_items(offset=offset,limit=100)
            for item in page['items']:
                if item['source']=='saved_case':
                    raw=self.evidence._record(item['id'])
                    if not raw['retained_original']:continue
                elif item['split']!='train':continue
                source.append(self._public(item))
            offset+=100
            if offset>=page['total']:break
        return sorted(source,key=lambda row:row['id'])

    @sanitized
    def list_collections(self):
        rows=self._rows()
        collections=[dict(id='source',name='Source images',count=sum(r['collection_id']=='source' for r in rows),
            scope='Admitted source-training images only',status='available')]
        for n,case in enumerate(self.store.list_cases(),1):
            cid='case_'+case['id'];count=sum(r['collection_id']==cid for r in rows)
            if count:collections.append(dict(id=cid,name='Saved images '+str(n),count=count,
                scope='User-managed retained images, separate from source research',status='available'))
        return collections

    @sanitized
    def items(self,collection_id):
        require(type(collection_id) is str,'Invalid collection.')
        if collection_id!='source':
            require(collection_id.startswith('case_'),'Collection was not found.','not_found')
            identifier(collection_id[5:])
            case=self.store.get_case(collection_id[5:])
            require(not case['trashed'],'Collection is in trash.','case_trashed')
        return [{k:r[k] for k in ('id','image_sha256','group_id','collection_id')}
                for r in self._rows() if r['collection_id']==collection_id]

    @sanitized
    def get_item(self,item_id):
        identifier(item_id)
        item=next((r for r in self._rows() if r['id']==item_id),None)
        require(item is not None,'Image was not found in an active collection.','not_found')
        return item

    @sanitized
    def read_image(self,item_id):
        self.get_item(item_id)
        return self.evidence.read_image(item_id)

    @sanitized
    def preview(self,item_id):
        self.get_item(item_id)
        return self.evidence.preview(item_id)
