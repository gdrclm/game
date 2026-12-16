"""Render every page for the contact sheet and check the page bounds."""
import sys
from pathlib import Path
import pymupdf
from PIL import Image
folder=Path(sys.argv[1])
doc=pymupdf.open(folder/'atlas.pdf')
for start in range(0,len(doc),6):
    sheet=Image.new('RGB',(1260,660),'#dddddd')
    for j,page in enumerate(list(doc)[start:start+6]):
        assert all(page.rect.contains(pymupdf.Rect(block[:4])) for block in page.get_text('blocks'))
        pix=page.get_pixmap(matrix=pymupdf.Matrix(5/12,5/12))
        sheet.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(420*(j%3),330*(j//3)))
    sheet.save(folder/f'check{start}.png')
print(len(doc),'pages')
