"""Wrap reviewed slide renders into an image-only reference PDF.

The editable PowerPoint remains authoritative. This never edits slide artwork.
"""
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas


def export_preview(render_directory, output_path):
    render_directory, output_path = Path(render_directory), Path(output_path)
    if output_path.exists():
        raise ValueError('Refuse to overwrite an existing preview PDF')
    images = [render_directory / f'slide-{number:02}.png' for number in range(1,33)]
    if not all(image.is_file() for image in images):
        raise ValueError('The exact 32 reviewed page renders are required')
    for image in images:
        with Image.open(image) as opened:
            if opened.size != (1600,900):
                raise ValueError('Unexpected reviewed-render dimensions')
    canvas = Canvas(str(output_path),pagesize=(960,540),pageCompression=1)
    canvas.setTitle('LeafLab Flowers Focus - image-rendered reference preview')
    canvas.setAuthor('LeafLab presentation team')
    canvas.setSubject('32-slide image-only preview. The editable PPTX is authoritative.')
    for image in images:
        canvas.drawImage(str(image),0,0,width=960,height=540,mask='auto')
        canvas.showPage()
    canvas.save()
    reader = PdfReader(output_path)
    if len(reader.pages) != 32:
        raise ValueError('Expected 32 reference pages')
    for number,page in enumerate(reader.pages,1):
        if tuple(map(float,page.mediabox))[2:] != (960,540):
            raise ValueError('Unexpected PDF page size')
        embedded = page.images[0].image.convert('RGB')
        with Image.open(images[number-1]) as source:
            if embedded.tobytes() != source.convert('RGB').tobytes():
                raise ValueError(f'Preview image bytes changed on page {number}')
    return {'path':str(output_path),'pages':32,'imageOnlyReference':True,
            'allEmbeddedImagesPixelIdenticalToReviewedRenders':True,
            'editablePptxAuthoritative':True,'sha256':hashlib.sha256(output_path.read_bytes()).hexdigest()}


if __name__=='__main__':
    print(json.dumps(export_preview(*sys.argv[1:3])))
