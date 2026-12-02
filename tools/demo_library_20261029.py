"""A separate, GET-only index of existing demos. Never starts a model or app."""
import html
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

SUPPORT = Path('/Users/virayatta/Library/Application Support')
DOWNLOADS = Path('/Users/virayatta/Downloads')
ROOT = SUPPORT / 'LeafLab-Demo-Library-20261029'
FULL = 'http://127.0.0.1:58815/contact/#'

APPS = [
    dict(id='full-research', title='Full research studio / Claim Test', date='26 October', url=FULL + '/tomato/live', note='The broader earlier app: Tomato experiments, Flowers studies, cases, methods and research history.', image=ROOT / 'qa/full-research.png'),
    dict(id='research-instruments', title='Research instruments', date='25 October', url='http://127.0.0.1:51599/contact/#/tomato/live', note='The earlier three research tools and evidence-led exploration.'),
    dict(id='contact-two-workspaces', title='CONTACT workspaces', date='22 October', url='http://127.0.0.1:55240/contact/#/tomato/live', note='Tomato and Flowers inside the larger research interface.'),
    dict(id='original-workspace', title='Earlier LeafLab / CONTACT', date='22 October', url='http://127.0.0.1:56048/contact/#/tomato/live', note='The original retained local workspace, separate from the latest presenter.'),
    dict(id='visual-upgrade', title='Evidence Walk / visual-upgrade build', date='24 October', url='http://127.0.0.1:55833/contact/#/tomato/live', note='Earlier research-opening, image inspection and connected evidence routes.'),
    dict(id='field-guide', title='Field Guide integration', date='28 October', url='http://127.0.0.1:52709/contact/#/tomato/guide', note='Tomato and Flowers photo recognition with retained examples and reference photos.', image=SUPPORT / 'LeafLab-FieldGuide-A093-20261028/qa/final-tomato-desktop.png'),
    dict(id='native-presenter', title='Live image workbench', date='29 October', url='http://127.0.0.1:60896/presenter/', note='Whole photograph / freely drawn crop, plus Flowers A/B comparison.', image=ROOT / 'qa/native-presenter.png'),
    dict(id='connected', title='Connected Tomato → Flowers → Pull apart', date='29 October', url='http://127.0.0.1:64834/presenter/connected-v4.html', note='Current presentation path. Inspect whole / detail / together branch outputs.', image=SUPPORT / 'LeafLab-Presenter-TenView-20261029/qa/connected-v1/branches-1440.png'),
    dict(id='expert-presenter', title='Expert final image-workbench prototype', date='28 October', url='http://127.0.0.1:56879/', note='The supplied connected prototype before local native integration.'),
]

TOOLS = [
    ('Saved crop comparison', FULL + '/tomato/claim-test?case=E02&comparison=crop', 'Original, wider view and close crop; recorded answers and ten captured inputs.'),
    ('Background experiment', FULL + '/tomato/context-trial', 'Original / Light / Dark across all twelve saved photographs.'),
    ('Tomato historical comparison', FULL + '/tomato/chapters/application-comparison/outcomes', 'Compact versus Qwen, outcome groups and the matching case table.'),
    ('Public-photo check', FULL + '/tomato/public-check', 'All ten public-photo outcomes, including failures.'),
    ('Optional live crop lab', FULL + '/tomato/challenge', 'The earlier explicit-run local crop interface; no inference is triggered by this library.'),
    ('Flowers teaching comparison', FULL + '/flowers/phases/fixed', 'Four recipes, paired results, linked tables and the control comparison.'),
    ('Adaptive gate board', FULL + '/flowers/phases/adaptive', 'The four original adaptive requirements, observations and conclusions.'),
    ('Bridge comparator', FULL + '/flowers/supplement', 'The separate supplementary teaching comparison.'),
    ('Research atlas', FULL + '/research', 'The retained study history and source trail.'),
    ('Method blueprint', FULL + '/flowers/method', 'Training objectives, model structure and deployment distinction.'),
    ('Saved Flowers cases', FULL + '/flowers/cases', 'Case inspection and paired saved outcomes.'),
    ('Seeing & Teaching Lab — saved view', '/media/teaching-connections', 'The earlier teaching-switch appearance. Original preview server is offline; its saved build remains.'),
]

def archived(id, title, folder, image=None, entry='build/index.html'):
    base = SUPPORT / folder
    return dict(id=id, title=title, root=base, entry=base / entry if entry else None,
                image=base / image if image else None)

ARCHIVES = [
    archived('claim-test', 'The Claim Test — first core build', 'LeafLab-Claim-Test-A081-20261025', entry='contact/index.html'),
    archived('instruments-a082', 'Three research instruments — earlier build', 'LeafLab-Research-Instruments-A082-20261025', entry='contact/index.html'),
    archived('trace-polish', 'Advanced polish / pixel-trace fix', 'LeafLab-Polish-Trace-Fix-20261026', entry='contact/index.html'),
    archived('adaptive-workbench', 'Adaptive comparison workbench', 'LeafLab-Adaptive-Workbench-20261026', entry='contact/index.html'),
    archived('comparison-direction', 'Large comparison-stage direction', 'LeafLab-Compare-Demo-20261027', 'qa/tomato-models-final.png', entry=None),
    archived('light-table-original', 'Seeing & Teaching Lab — original', 'LeafLab-LightTable-20261027', 'qa/08-opening-final.png'),
    archived('light-table-clarity', 'Seeing & Teaching Lab — clarity update', 'LeafLab-LightTable-20261027', 'qa/clarity-flowers.png', entry='clarity-build/index.html'),
    archived('large-result-numbers', 'Large numbers / clearer Flowers results', 'LeafLab-ClearResults-20261028', 'flowers-1440.png'),
    archived('teaching-trial', 'Teaching Trial — Inspect / Teach / Compare', 'LeafLab-TeachingTrial-20261028', 'qa/tomato-opening-1440.png'),
    archived('teaching-connections', 'Teaching connections — visible A/B changes', 'LeafLab-TeachingConnections-20261028', 'qa/final-B-1440.png'),
    archived('result-first', 'Result-first teaching page', 'LeafLab-ResultFirst-20261028', 'qa/final-a1440.png'),
    archived('visible-selection', 'Ten-input selection and geometry inspector', 'LeafLab-VisibleSelection-20261028', 'qa/teaching-main-1440.png'),
    archived('team-pr-design', 'Your team’s PR design / big numbers', 'LeafLab-PR1-20261028', 'opening.png'),
    archived('presenter-first', 'First native presenter integration', 'LeafLab-Presenter-Live-20261029', entry='demo/index.html'),
    archived('presentation-studio', 'Expert Presentation Studio review', 'LeafLab-PresentationStudio-Review-20261028', 'teach-B-1280.png', entry=None),
]

PROTOTYPES = [
    dict(id='playable', title='The Seeing & Teaching Lab — supplied playable', path=DOWNLOADS / 'LeafLab_Playable.html', note='Expert-supplied standalone prototype; saved data, not newly verified live inference.'),
    dict(id='aperture', title='APERTURE', path=DOWNLOADS / 'APERTURE.html', note='The expert’s image-interaction proposal, preserved as supplied.'),
    dict(id='preview', title='LeafLab earlier preview', path=DOWNLOADS / 'LeafLab_Preview.html', note='The retained standalone expert preview.'),
    dict(id='field-guide-prototype', title='Field Guide — supplied standalone prototype', path=DOWNLOADS / 'LeafLab_Field_Guide.html', note='The retained earlier image-first concept. Select a photograph to populate its query/reference panes.'),
    dict(id='keep-and-extend', title='Keep & Extend / Pull apart proposal', path=DOWNLOADS / 'LeafLab_Three_Options_and_Prototype_Plan.html', note='The proposal and interaction preview that preceded Pull apart.'),
]

# Four previously reachable recent preview processes ended during this inventory.
# Preserve their addresses/files, but never present those addresses as live.
for item in APPS:
    item['available'] = item['id'] not in {'field-guide', 'native-presenter', 'connected', 'expert-presenter'}
    if item['available']:
        item['image'] = ROOT / ('qa/' + item['id'] + '.png')
for item in PROTOTYPES:
    item['image'] = ROOT / ('qa/prototype-' + item['id'] + '.png')

def inventory():
    def clean(row):
        result = {key: str(value) if isinstance(value, Path) else value for key, value in row.items()}
        if row.get('entry') is not None:
            result['entry_present'] = Path(row['entry']).is_file()
        if row.get('root') is not None:
            result['folder_present'] = Path(row['root']).is_dir()
        if row.get('path') is not None:
            result['file_present'] = Path(row['path']).is_file()
        if row.get('image') is not None:
            result['preview_present'] = Path(row['image']).is_file()
        return result
    return dict(checked_date='2026-10-29', check='Initially nine roots responded. Fresh readback: five respond, four recent preview processes no longer listen. No original process was stopped/restarted by this library. Not a full-flow test.',
                apps=[clean(x) for x in APPS], archives=[clean(x) for x in ARCHIVES], prototypes=[clean(x) for x in PROTOTYPES],
                tools=[dict(title=x[0], url=x[1], note=x[2]) for x in TOOLS], models_started=0)

def media():
    return {row['id']: Path(row['image']) for row in APPS + ARCHIVES + PROTOTYPES if row.get('image') is not None}

def page():
    esc = lambda value: html.escape(str(value), quote=True)
    def picture(row):
        image = row.get('image')
        return f'<a href="/media/{esc(row["id"])}" target="_blank" rel="noopener"><img loading="lazy" src="/media/{esc(row["id"])}" alt="Saved appearance: {esc(row["title"])}"></a>' if image and Path(image).is_file() else ''
    def app_card(row):
        action = f'<a class="open" href="{esc(row["url"])}" target="_blank" rel="noopener">Open this demo ↗</a>' if row['available'] else '<p class="muted">Preview server currently offline. Saved files remain; it has not been restarted.</p>'
        status = 'OPEN NOW' if row['available'] else 'PRESERVED · SERVER OFFLINE'
        return f'<article>{picture(row)}<p class="tag">{status} · {esc(row["date"])}</p><h3>{esc(row["title"])}</h3><p>{esc(row["note"])}</p>{action}</article>'
    app_cards = ''.join(app_card(row) for row in APPS)
    def archive_card(row):
        action = f'<a class="open" href="/media/{esc(row["id"])}" target="_blank" rel="noopener">Saved view ↗</a>' if row.get('image') and row['image'].is_file() else '<p class="muted">No saved preview image indexed.</p>'
        status = 'BUILD KEPT' if row.get('entry') and row['entry'].is_file() else 'REVIEW FILES KEPT'
        return f'<article>{picture(row)}<p class="tag">SAVED VERSION · {status}</p><h3>{esc(row["title"])}</h3><p>Original files remain on this computer. This card does not restart or overwrite that version.</p>{action}</article>'
    archive_cards = ''.join(archive_card(row) for row in ARCHIVES)
    prototype_cards = ''.join(f'<article>{picture(row)}<p class="tag">SUPPLIED EXPERT PROTOTYPE</p><h3>{esc(row["title"])}</h3><p>{esc(row["note"])}</p><a class="open" href="/prototype/{esc(row["id"])}.html" target="_blank" rel="noopener">Open supplied prototype ↗</a></article>' for row in PROTOTYPES if row['path'].is_file())
    tool_links = ''.join(f'<a class="tool" href="{esc(url)}" target="_blank" rel="noopener"><strong>{esc(title)}</strong><span>{esc(note)}</span></a>' for title, url, note in TOOLS)
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab — earlier demos</title>
<style>body{{margin:0;background:#f5f2e9;color:#183e32;font:16px/1.55 system-ui,sans-serif}}main{{max-width:1440px;margin:auto;padding:32px;display:flex;flex-direction:column}}header{{order:0}}#apps{{order:1}}#prototypes{{order:2}}#saved{{order:3}}#tools{{order:4}}footer{{order:5}}h1,h2,h3{{font-family:Georgia,serif;font-weight:400;line-height:1.15}}h1{{font-size:52px;margin:14px 0}}h2{{font-size:36px;margin-top:54px}}h3{{font-size:26px;margin:12px 0}}a{{color:inherit}}header{{border-bottom:1px solid #bcc7b8;padding-bottom:30px}}header>p{{max-width:900px}}nav{{display:flex;gap:22px;flex-wrap:wrap;margin-top:24px}}.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}}article{{border-top:2px solid #b7bda9;padding:16px 0 22px}}article img{{width:100%;height:210px;object-fit:contain;background:#e9e7dc}}.tag{{font-size:11px;letter-spacing:.08em;color:#606b5b}}.open{{display:inline-block;background:#183e32;color:white;padding:10px 17px;text-decoration:none;border-radius:4px;margin-top:5px}}.muted{{color:#687064}}.tools{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}.tool{{background:#e8e0ef;padding:18px;text-decoration:none;border-radius:4px}}.tool span{{display:block;font-size:14px;margin-top:6px}}.notice{{border-left:4px solid #b44e35;padding-left:18px}}footer{{margin-top:45px;border-top:1px solid #bcc7b8;padding-top:18px;font-size:13px}}@media(max-width:950px){{.grid,.tools{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}@media(max-width:600px){{.grid,.tools{{grid-template-columns:1fr}}h1{{font-size:38px}}}}</style>
<main><header><p class="tag">LEAFLAB · DEMO LIBRARY · 29 OCTOBER 2026</p><h1>The earlier demos are still here</h1><p>The latest three-stop workbench is one presentation path. Many older tools remain in the larger research app, and additional builds and expert prototypes are preserved separately.</p><p class="notice">No models run from this library. Your tabs, saved files and unsaved results have not been changed. Five earlier apps respond; four recent preview servers are currently offline. Open a live app to use its own controls; supplied prototypes use their own saved-data behavior.</p><nav><a href="#tools">Find an earlier tool</a><a href="#apps">5 apps open now + 4 preserved</a><a href="#saved">15 saved versions</a><a href="#prototypes">5 expert prototypes</a><a href="/inventory.json">Exact file inventory</a></nav></header>
<section id="tools"><h2>Looking for one of these?</h2><div class="tools">{tool_links}</div></section>
<section id="apps"><h2>Earlier apps and recent workbenches</h2><p class="muted">Open now means its entry responded on the final check. Offline previews remain labelled; this is not a new test of every control.</p><div class="grid">{app_cards}</div></section>
<section id="saved"><h2>Older looks and builds</h2><p class="muted">Saved view means an actual earlier screenshot. These are not silently restored over your current app; some old preview servers are no longer running.</p><div class="grid">{archive_cards}</div></section>
<section id="prototypes"><h2>Your experts’ supplied prototypes</h2><p class="muted">Preserved as supplied. No claim that these are newly integrated or scientifically revalidated.</p><div class="grid">{prototype_cards}</div></section>
<footer>This index is separate from every demo. It exposes only these explicitly selected previews/prototypes, never workspaces, databases, model weights or arbitrary directories. No training, inference or GPU request was issued to build this library.</footer></main></html>'''.encode()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; font-src 'self' data:; frame-src 'self'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == '/':
            return self.send(page(), 'text/html; charset=utf-8')
        if path == '/inventory.json':
            return self.send(json.dumps(inventory(), indent=2).encode(), 'application/json')
        images = {'/media/' + key: value for key, value in media().items()}
        prototypes = {'/prototype/' + row['id'] + '.html': row['path'] for row in PROTOTYPES}
        file = images.get(path) or prototypes.get(path)
        if file and file.is_file() and not file.is_symlink():
            return self.send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        self.send_error(404)

    def do_POST(self):
        self.send_error(405, 'This library is read-only')

    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST

def main():
    ROOT.mkdir(exist_ok=True)
    marker = ROOT / 'server.json'
    previous = None
    if marker.exists():
        if sys.argv[1:] != ['--replace-owned-index']:
            raise SystemExit('Inspect the existing library marker/process before any recovery')
        previous = json.loads(marker.read_text())
        try:
            os.kill(previous['pid'], 0)
        except ProcessLookupError:
            pass
        else:
            raise SystemExit('The existing index process still exists; refusing a duplicate')
    server = ThreadingHTTPServer(('127.0.0.1', previous['port'] if previous else 0), Handler)
    record = dict(pid=os.getpid(), port=server.server_port, url=f'http://127.0.0.1:{server.server_port}/',
                  models_started=0, scope='GET-only demo index; no original server changed')
    if previous:
        record['previous_owned_index_pid'] = previous['pid']
    with marker.open('w' if previous else 'x') as out:
        json.dump(record, out, indent=2)
    print(json.dumps(record), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
