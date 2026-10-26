"""Read-only UI QA. Real compact evidence/static routes; no model import or POST."""
import builtins
import json
from pathlib import Path
import tempfile

original_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name.split('.')[0] in {'torch', 'torchvision', 'transformers', 'numpy', 'PIL', 'faiss', 'open_clip'}:
        raise RuntimeError('No model or image processing is permitted in UI QA')
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded_import

from leaflab.app.server import Handler, RequestError, make_server
from leaflab.storage import Store

class ReadOnlyHandler(Handler):
    def route(self, path, query, body):
        if self.command != 'GET':
            raise RequestError('QA rejects every mutation; no native worker exists.', 405)
        if path == '/api/demo/readiness':
            self.send(200, {'schema':'leaflab_demo_readiness_v1','default_task_id':'tomato','tasks':[
                {'task_id':task,'display_name':task.title(),'ready':False,'status':'unavailable','reason':'Read-only browser QA; no native inference','model_id':model,'class_count':classes}
                for task,model,classes in [('tomato','tomato_compact_retained_v1',3),('flowers','flowers_fixed:view_matched:17',102)]]})
            return
        if path not in {'/api/completed-studies','/api/completed-studies/export','/api/research-catalog','/api/research-catalog/export','/api/contact-details'}:
            raise RequestError('Route not admitted in read-only UI QA', 405)
        return super().route(path,query,body)

if __name__ == '__main__':
    repo=Path(__file__).resolve().parents[3]
    with tempfile.TemporaryDirectory(prefix='leaflab-evidence-table-qa-') as directory:
        server=make_server(Store(Path(directory).resolve()/'workspace'),repo,port=0)
        server.RequestHandlerClass=ReadOnlyHandler
        print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}/','worker_started':False,'all_mutations_rejected':True}),flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally: server.server_close()
