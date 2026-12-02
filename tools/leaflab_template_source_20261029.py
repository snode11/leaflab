"""Read native expert template geometry/styles; never render or alter artwork.

Only source-preserving OOXML transcription. Botanical paths are the expert's
original editable paths, not generated illustrations. Photos are reused by SHA.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
EMU = 9525
FOLIOS = [1, 5, 11, 19, 23, 24, 30, 34]


def local(node):
    return node.tag.rsplit('}', 1)[-1]


def child(node, path):
    return None if node is None else node.find(path, NS)


def emu(value):
    return int(value or 0) / EMU


class Template:
    def __init__(self, source, photos):
        self.source = Path(source)
        self.zip = zipfile.ZipFile(source)
        self.photo_map = {hashlib.sha256(p.read_bytes()).hexdigest(): str(p)
                          for p in Path(photos).iterdir() if p.is_file()}
        theme = ET.fromstring(self.zip.read('ppt/theme/theme1.xml'))
        self.colors = {local(n): '#' + next(iter(n)).get('val')
                       for n in theme.find('a:themeElements/a:clrScheme', NS)}
        self.colors.update(bg1=self.colors['lt1'], bg2=self.colors['lt2'],
                           tx1=self.colors['dk1'], tx2=self.colors['dk2'])
        self.fonts = dict(major=theme.find('a:themeElements/a:fontScheme/a:majorFont/a:latin', NS).get('typeface'),
                          minor=theme.find('a:themeElements/a:fontScheme/a:minorFont/a:latin', NS).get('typeface'))

    def xml(self, name):
        return ET.fromstring(self.zip.read(name))

    def rels(self, name):
        filename = posixpath.join(posixpath.dirname(name), '_rels', posixpath.basename(name) + '.rels')
        if filename not in self.zip.namelist():
            return {}
        return {n.get('Id'): dict(type=n.get('Type').rsplit('/', 1)[-1],
                                 target=posixpath.normpath(posixpath.join(posixpath.dirname(name), n.get('Target'))).lstrip('/'))
                for n in self.xml(filename)}

    def color(self, node, fallback='#173C31'):
        if node is None:
            return fallback
        if local(node) == 'solidFill':
            node = next(iter(node), None)
        if node is None:
            return fallback
        value = self.colors.get(node.get('val'), fallback) if local(node) == 'schemeClr' else '#' + node.get('val', fallback.lstrip('#'))
        alpha = child(node, 'a:alpha')
        return value + ('/' + str(int(alpha.get('val')) / 1000) if alpha is not None else '')

    def fill(self, node, fallback='none'):
        if node is None:
            return fallback
        if child(node, 'a:noFill') is not None:
            return 'none'
        return self.color(child(node, 'a:solidFill'), fallback)

    def line(self, node):
        line = child(node, 'a:ln')
        if line is None:
            return dict(fill='none', width=0)
        result = dict(fill=self.fill(line), width=emu(line.get('w')), style='solid')
        return result

    def ph(self, element):
        node = element.find('.//p:ph', NS)
        return None if node is None else (node.get('type', 'body'), int(node.get('idx', 0)))

    def effective(self, element, inherited):
        identity = self.ph(element)
        return next((n for n in inherited if self.ph(n) == identity), None) if identity else None

    def position(self, element, inherited=None, affine=(1, 1, 0, 0)):
        x = child(element, 'p:spPr/a:xfrm')
        if x is None:
            x = child(element, 'p:xfrm')
        if x is None:
            x = child(inherited, 'p:spPr/a:xfrm')
        if x is None:
            return dict(left=0, top=0, width=0, height=0)
        off, ext = child(x, 'a:off'), child(x, 'a:ext')
        sx, sy, dx, dy = affine
        result = dict(left=emu(off.get('x')) * sx + dx, top=emu(off.get('y')) * sy + dy,
                      width=emu(ext.get('cx')) * sx, height=emu(ext.get('cy')) * sy)
        if x.get('rot'):
            result['rotation'] = int(x.get('rot')) / 60000
        if x.get('flipH') == '1':
            result['horizontalFlip'] = True
        if x.get('flipV') == '1':
            result['verticalFlip'] = True
        return result

    def text(self, element, inherited=None):
        bodies = [child(n, 'p:txBody') for n in (inherited, element)]
        body = bodies[1]
        if body is None:
            body = child(element, 'a:txBody')
            bodies[1] = body
        style = dict(typeface=self.fonts['minor'], fontSize=24, color=self.colors['tx1'],
                     bold=False, alignment='left', verticalAlignment='middle',
                     insets=0, autoFit='none', wrap='none')
        for tx in bodies:
            if tx is None:
                continue
            bp = child(tx, 'a:bodyPr')
            if bp is not None:
                style['verticalAlignment'] = {'ctr': 'middle', 't': 'top', 'b': 'bottom'}.get(bp.get('anchor'), 'middle')
                style['wrap'] = 'square' if bp.get('wrap') == 'square' else 'none'
                style['insets'] = {name: emu(bp.get(key)) for key, name in [('lIns', 'left'), ('rIns', 'right'), ('tIns', 'top'), ('bIns', 'bottom')]}
            paragraphs = tx.findall('a:p', NS)
            nodes = [child(tx, 'a:lstStyle/a:defPPr'), child(tx, 'a:lstStyle/a:lvl1pPr')]
            if paragraphs:
                nodes.append(child(paragraphs[0], 'a:pPr'))
            for pp in nodes:
                if pp is None:
                    continue
                if pp.get('algn'):
                    style['alignment'] = {'l': 'left', 'ctr': 'center', 'r': 'right', 'just': 'justify'}[pp.get('algn')]
                self.apply_rpr(style, child(pp, 'a:defRPr'))
            if paragraphs:
                self.apply_rpr(style, child(paragraphs[0], 'a:r/a:rPr'))
                self.apply_rpr(style, child(paragraphs[0], 'a:endParaRPr'))
        paragraphs = [] if body is None else body.findall('a:p', NS)
        texts = [''.join(n.text or '' for n in p.findall('.//a:t', NS)) for p in paragraphs]
        return '\n'.join(texts), style

    def apply_rpr(self, style, node):
        if node is None:
            return
        if node.get('sz'):
            style['fontSize'] = int(node.get('sz')) / 100 * 4 / 3
        if node.get('b') is not None:
            style['bold'] = node.get('b') == '1'
        if node.get('i') is not None:
            style['italic'] = node.get('i') == '1'
        font = child(node, 'a:latin')
        if font is not None:
            value = font.get('typeface')
            style['typeface'] = self.fonts['major'] if value == '+mj-lt' else self.fonts['minor'] if value == '+mn-lt' else value
        solid = child(node, 'a:solidFill')
        if solid is not None:
            style['color'] = self.color(solid)

    def paths(self, props):
        result = []
        for p in props.findall('a:custGeom/a:pathLst/a:path', NS):
            commands = []
            for node in p:
                points = [dict(x=float(pt.get('x')), y=float(pt.get('y'))) for pt in node]
                kind = local(node)
                if kind in ('moveTo', 'lnTo'):
                    commands.append({'moveTo' if kind == 'moveTo' else 'lineTo': points[0]})
                elif kind == 'cubicBezTo':
                    a, b, c = points
                    commands.append(dict(cubicBezTo=dict(x1=a['x'], y1=a['y'], x2=b['x'], y2=b['y'], **c)))
                elif kind == 'close':
                    commands.append(dict(close={}))
                else:
                    raise ValueError('Unsupported original path command: ' + kind)
            result.append(dict(width=float(p.get('w')), height=float(p.get('h')), commands=commands))
        return result

    def elements(self, tree, rels, inherited=(), affine=(1, 1, 0, 0)):
        result = []
        for element in tree:
            kind = local(element)
            if kind in ('nvGrpSpPr', 'grpSpPr', 'extLst'):
                continue
            if kind == 'grpSp':
                x = child(element, 'p:grpSpPr/a:xfrm')
                off, ext, co, ce = [child(x, 'a:' + k) for k in ('off', 'ext', 'chOff', 'chExt')]
                sx, sy, dx, dy = affine
                ax, ay = int(ext.get('cx')) / int(ce.get('cx')), int(ext.get('cy')) / int(ce.get('cy'))
                new = (sx * ax, sy * ay, dx + sx * (emu(off.get('x')) - ax * emu(co.get('x'))),
                       dy + sy * (emu(off.get('y')) - ay * emu(co.get('y'))))
                result.extend(self.elements(element, rels, (), new))
                continue
            base = self.effective(element, inherited)
            pos = self.position(element, base, affine)
            info = element.find('.//p:cNvPr', NS)
            name = info.get('name') if info is not None else kind
            identity = self.ph(element)
            if kind == 'pic':
                blip = child(element, 'p:blipFill/a:blip')
                raw = self.zip.read(rels[blip.get('{' + NS['r'] + '}embed')]['target'])
                digest = hashlib.sha256(raw).hexdigest()
                if digest not in self.photo_map:
                    raise ValueError('No canonical source photograph for ' + name)
                crop = child(element, 'p:blipFill/a:srcRect')
                row = dict(kind='image', name=name, position=pos, path=self.photo_map[digest], sha256=digest, fit='cover')
                if crop is not None:
                    row['crop'] = {target: int(crop.get(source, 0)) / 100000 for source, target in [('l','left'),('r','right'),('t','top'),('b','bottom')]}
            elif kind == 'graphicFrame':
                tbl = element.find('.//a:tbl', NS)
                if tbl is None:
                    raise ValueError('Unexpected non-table source graphic')
                values, cells = [], []
                for tr in tbl.findall('a:tr', NS):
                    vrow, crow = [], []
                    for tc in tr.findall('a:tc', NS):
                        text, style = self.text(tc)
                        tcpr = child(tc, 'a:tcPr')
                        style['insets'] = dict(left=emu(tcpr.get('marL', 0)), right=emu(tcpr.get('marR', 0)), top=emu(tcpr.get('marT', 0)), bottom=emu(tcpr.get('marB', 0)))
                        vrow.append(text)
                        crow.append(dict(style=style, fill=self.fill(tcpr), bottom=self.line_of(child(tcpr, 'a:lnB'))))
                    values.append(vrow); cells.append(crow)
                row = dict(kind='table', name=name, position=pos, values=values, cells=cells,
                           widths=[emu(c.get('w')) for c in tbl.findall('a:tblGrid/a:gridCol', NS)],
                           heights=[emu(r.get('h')) for r in tbl.findall('a:tr', NS)])
            elif kind in ('sp', 'cxnSp'):
                props = child(element, 'p:spPr')
                if child(props, 'a:xfrm') is None and base is not None:
                    props = child(base, 'p:spPr')
                geometry = child(props, 'a:prstGeom')
                geometry = geometry.get('prst') if geometry is not None else 'custom' if child(props, 'a:custGeom') is not None else 'textbox'
                text, style = self.text(element, base)
                row = dict(kind='shape', name=name, geometry=geometry, position=pos, fill=self.fill(props), line=self.line(props), text=text, style=style)
                if geometry == 'custom':
                    row['customPaths'] = self.paths(props)
                if identity:
                    row['placeholder'] = dict(type=identity[0], index=identity[1])
                if geometry == 'roundRect':
                    row['borderRadius'] = 8
            else:
                raise ValueError('Unexpected native element: ' + kind)
            result.append(row)
        return result

    def line_of(self, node):
        return dict(fill=self.fill(node), width=emu(node.get('w'))) if node is not None else dict(fill='none', width=0)

    def export(self):
        def trees(kind):
            paths = [n for n in self.zip.namelist() if Path(n).parent.as_posix() == 'ppt/' + kind and n.endswith('.xml')]
            return sorted(paths, key=lambda p: int(''.join(filter(str.isdigit, Path(p).stem))))
        layouts, masters = {}, {}
        for kind, target in [('slideMasters', masters), ('slideLayouts', layouts)]:
            for name in trees(kind):
                root = self.xml(name); rels = self.rels(name); tree = root.find('p:cSld/p:spTree', NS)
                parent = next((r['target'] for r in rels.values() if r['type'] == 'slideMaster'), None)
                target[name] = dict(name=root.find('p:cSld', NS).get('name'), parent=parent,
                                    elements=self.elements(tree, rels))
        slides = []
        for i, name in enumerate(trees('slides')):
            root = self.xml(name); rels = self.rels(name)
            layout_name = next(r['target'] for r in rels.values() if r['type'] == 'slideLayout')
            inherited = list(self.xml(layout_name).find('p:cSld/p:spTree', NS))
            master = masters[layouts[layout_name]['parent']]
            background = [e for e in master['elements'] if not e.get('placeholder')]
            background += [e for e in layouts[layout_name]['elements'] if not e.get('placeholder')]
            owned = self.elements(root.find('p:cSld/p:spTree', NS), rels, inherited)
            slides.append(dict(folio=FOLIOS[i], layout=layout_name, background=background, elements=owned))
        return dict(schema='leaflab.expert-template-native-source.v1', source=str(self.source),
                    source_sha256=hashlib.sha256(self.source.read_bytes()).hexdigest(),
                    colors=self.colors, fonts=self.fonts, masters=masters, layouts=layouts, slides=slides)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--photos', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    value = Template(args.source, args.photos).export()
    with args.output.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
    print(json.dumps(dict(path=str(args.output), masters=len(value['masters']), layouts=len(value['layouts']),
                          slides=[dict(n=s['folio'], elements=len(s['elements']), decorations=len(s['background'])) for s in value['slides']]), indent=2))


if __name__ == '__main__':
    main()
