#!/usr/bin/env python3
"""Minimal xlsx, ods, pptx and odp packages for officeimport; stdlib only."""
from pathlib import Path
import struct, sys, zlib
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
if len(sys.argv) != 2:
    raise SystemExit('usage: officeimport.py OUTPUT_DIRECTORY')
ROOT = Path(sys.argv[1])
ROOT.mkdir(parents=True, exist_ok=True)


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


PNG = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0)) + \
    chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00\xff')) + chunk(b'IEND', b'')


def package(name, parts, mimetype=None):
    with ZipFile(ROOT / name, 'w', compression=ZIP_DEFLATED) as z:
        if mimetype:
            z.writestr('mimetype', mimetype, compress_type=ZIP_STORED)
        for path, data in parts.items():
            z.writestr(path, data)


R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'


def rels(*targets):
    return f'<Relationships xmlns="{PR}">' + ''.join(
        f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="{t}"/>' for i, (kind, t) in enumerate(targets, 1)) + \
        '</Relationships>'


S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
package('book.xlsx', {
    '_rels/.rels': rels(('officeDocument', 'xl/workbook.xml')),
    'xl/workbook.xml': f'<workbook xmlns="{S}" xmlns:r="{R}"><sheets>'
                       f'<sheet name="Budget 2026" sheetId="1" r:id="rId1"/><sheet name="Notes" sheetId="2" r:id="rId2"/>'
                       '</sheets></workbook>',
    'xl/_rels/workbook.xml.rels': rels(('worksheet', 'worksheets/sheet1.xml'), ('worksheet', 'worksheets/sheet2.xml'),
                                       ('sharedStrings', 'sharedStrings.xml'), ('styles', 'styles.xml')),
    'xl/sharedStrings.xml': f'<sst xmlns="{S}"><si><t>Item</t></si><si><t>Cost</t></si>'
                            '<si><r><t>Rent </t></r><r><t>"flat"</t></r></si><si><t>café Ω</t></si></sst>',
    'xl/styles.xml': f'<styleSheet xmlns="{S}"><numFmts><numFmt numFmtId="164" formatCode="yyyy\\-mm\\-dd"/></numFmts>'
                     '<cellXfs><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>',
    'xl/worksheets/sheet1.xml': f'<worksheet xmlns="{S}"><sheetData>'
                                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                                '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>1200.5</v></c></row>'
                                '<row r="3"><c r="A3" t="s"><v>3</v></c><c r="B3"><v>-3</v></c></row>'
                                '<row r="4"><c r="A4" t="inlineStr"><is><t>Total</t></is></c>'
                                '<c r="B4"><f>SUM(B2:B3)</f><v>1197.5</v></c><c r="C4"><f>$B$2*2+B3</f><v>2398</v></c>'
                                '<c r="D4"><f>IF(B2&gt;0,1,2)</f><v>1</v></c></row>'
                                '<row r="5"><c r="A5" s="1"><v>46023</v></c><c r="B5" t="b"><v>1</v></c>'
                                '<c r="C5" t="str"><f>A1&amp;"!"</f><v>Item!</v></c></row>'
                                '</sheetData></worksheet>',
    'xl/worksheets/sheet2.xml': f'<worksheet xmlns="{S}"><sheetData>'
                                '<row r="1"><c r="A1" t="inlineStr"><is><t>@ not an image</t></is></c></row>'
                                '</sheetData></worksheet>',
})

O = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
     'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
     'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
     'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
     'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
     'xmlns:xlink="http://www.w3.org/1999/xlink"')
package('table.ods', {
    'content.xml': f'<office:document-content {O}><office:body><office:spreadsheet>'
                   '<table:table table:name="Sheet1">'
                   '<table:table-row><table:table-cell office:value-type="string"><text:p>Name</text:p></table:table-cell>'
                   '<table:table-cell office:value-type="float" office:value="2"><text:p>2</text:p></table:table-cell>'
                   '<table:table-cell table:number-columns-repeated="2" office:value-type="float" office:value="5">'
                   '<text:p>5</text:p></table:table-cell>'
                   '<table:table-cell table:formula="of:=[.B1]+[.C1]" office:value-type="float" office:value="7">'
                   '<text:p>7</text:p></table:table-cell>'
                   '<table:table-cell table:formula="of:=SUM([.B1:.D1])" office:value-type="float" office:value="12">'
                   '<text:p>12</text:p></table:table-cell></table:table-row>'
                   '<table:table-row table:number-rows-repeated="2"><table:table-cell table:number-columns-repeated="1024"/>'
                   '</table:table-row>'
                   '<table:table-row><table:table-cell office:value-type="date" office:date-value="2026-01-02">'
                   '<text:p>02/01/26</text:p></table:table-cell>'
                   '<table:table-cell office:value-type="string"><text:p>a<text:s text:c="2"/>b</text:p></table:table-cell>'
                   '</table:table-row>'
                   '<table:table-row table:number-rows-repeated="1048000"><table:table-cell table:number-columns-repeated="1024"/>'
                   '</table:table-row></table:table></office:spreadsheet></office:body></office:document-content>',
}, 'application/vnd.oasis.opendocument.spreadsheet')

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'


def sp(paras, ph=None):
    ph = '<p:ph type="%s"/>' % ph if ph else ''
    nv = f'<p:nvSpPr><p:cNvPr id="2" name="x"/><p:cNvSpPr/><p:nvPr>{ph}</p:nvPr></p:nvSpPr>'
    return f'<p:sp>{nv}<p:txBody>' + ''.join(f'<a:p><a:r><a:t>{t}</a:t></a:r></a:p>' for t in paras) + '</p:txBody></p:sp>'


def slide(body):
    return f'<p:sld xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>'


pic = '<p:pic><p:blipFill><a:blip r:embed="rId1"/></p:blipFill></p:pic>'
package('deck.pptx', {
    '_rels/.rels': rels(('officeDocument', 'ppt/presentation.xml')),
    'ppt/presentation.xml': f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst>'
                            '<p:sldId id="257" r:id="rId2"/><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>',
    'ppt/_rels/presentation.xml.rels': rels(('slide', 'slides/slide1.xml'), ('slide', 'slides/slide2.xml')),
    'ppt/slides/slide2.xml': slide(sp(['First body', '@home', '#tag']) + sp(['Opening title'], 'ctrTitle')),
    'ppt/slides/slide1.xml': slide(sp(['Second title'], 'title') + pic +
                                   '<p:sp><p:txBody><a:p><a:r><a:t>line one</a:t></a:r><a:br/>'
                                   '<a:r><a:t>line two</a:t></a:r></a:p></p:txBody></p:sp>'),
    'ppt/slides/_rels/slide1.xml.rels': rels(('image', '../media/image1.png')),
    'ppt/media/image1.png': PNG,
})

package('deck.odp', {
    'content.xml': f'<office:document-content {O}><office:body><office:presentation>'
                   '<draw:page draw:name="page1"><draw:frame presentation:class="outline"><draw:text-box>'
                   '<text:list><text:list-item><text:p>Point one</text:p></text:list-item></text:list></draw:text-box></draw:frame>'
                   '<draw:frame presentation:class="title"><draw:text-box><text:p>ODP title</text:p></draw:text-box></draw:frame>'
                   '<draw:frame><draw:image xlink:href="Pictures/pic.png"/></draw:frame>'
                   '<presentation:notes><draw:frame><draw:text-box><text:p>Speaker notes</text:p></draw:text-box></draw:frame>'
                   '</presentation:notes></draw:page>'
                   '</office:presentation></office:body></office:document-content>',
    'Pictures/pic.png': PNG,
}, 'application/vnd.oasis.opendocument.presentation')
