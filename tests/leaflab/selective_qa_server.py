"""Owned generated browser fixture, never a production launcher or policy switch."""
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import threading


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--receipt',type=Path)
    parser.add_argument('--verify-restore',type=Path)
    args=parser.parse_args()
    from leaflab.storage import Store
    if args.verify_restore:
        from leaflab.selective.records import SelectiveRecords
        store=Store(args.verify_restore,min_free_bytes=0)
        jobs=SelectiveRecords(store).list_jobs()['jobs']
        assert len(jobs)==1 and jobs[0]['result']['status']=='unavailable'
        assert any(c['title']=='Generated old case' for c in store.list_cases())
        print('generated restore: old case + unavailable check preserved')
        return
    assert args.receipt and args.receipt.is_absolute() and not args.receipt.exists()
    root=Path(tempfile.mkdtemp(prefix='leaflab-selective-browser-')).resolve()
    from PIL import Image,ImageDraw
    image=Image.new('RGB',(96,96),'#dee9de')
    ImageDraw.Draw(image).text((5,5),'GENERATED',fill='#203920')
    image.save(root/'generated.png')
    from leaflab.app.server import make_server
    from leaflab.app import evidence
    def forbidden(*args,**kwargs):raise AssertionError('native worker entry forbidden in generated QA')
    evidence.multiprocessing.get_context=forbidden
    store=Store(root/'workspace',min_free_bytes=0)
    store.create_case('Generated old case')
    server=make_server(store,root/'absent-native-assets',port=0)
    def shutdown(*args):threading.Thread(target=server.shutdown,daemon=True).start()
    signal.signal(signal.SIGTERM,shutdown);signal.signal(signal.SIGINT,shutdown)
    timer=threading.Timer(120,shutdown);timer.daemon=True;timer.start()
    fd=os.open(args.receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:
        json.dump(dict(url=f'http://127.0.0.1:{server.server_port}/#token={server.session_token}',
            root=str(root),image=str(root/'generated.png'),verification='generated_fixture'),stream)
    try:server.serve_forever()
    finally:
        timer.cancel();server.controller.shutdown();server.server_close()
        assert not {'torch','open_clip','transformers','experiments'} & set(sys.modules)
        print('generated browser fixture: zero ML imports; production admission empty',flush=True)


if __name__=='__main__':main()
