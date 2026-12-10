import argparse
import posixpath
import time
import zipfile
import xml.etree.ElementTree as ET
from decimal import Decimal


def local(tag):
    return tag.rsplit('}', 1)[-1]


def child(element, name):
    return next((e for e in element if local(e.tag) == name), None)


def rich_text(element):
    if element is None:
        return ''
    return ''.join(t.text or '' for e in element if local(e.tag) in ('t', 'r')
                   for t in ([e] if local(e.tag) == 't' else e)
                   if local(t.tag) == 't')


class Workbook:
    def __init__(self, archive):
        self.archive = archive
        root = ET.fromstring(archive.read('xl/workbook.xml'))
        rels = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
        paths = {r.attrib['Id']: (r.attrib['Type'].rsplit('/', 1)[-1],
                 posixpath.normpath(r.attrib['Target'].lstrip('/') if r.attrib['Target'].startswith('/')
                                    else posixpath.join('xl', r.attrib['Target'])))
                 for r in rels if r.attrib.get('TargetMode') != 'External'}
        self.sheets = {}
        for sheet in child(root, 'sheets'):
            if sheet.get('state', 'visible') != 'visible':
                continue
            rid = next(v for k, v in sheet.attrib.items() if local(k) == 'id')
            kind, path = paths[rid]
            if kind == 'worksheet':
                self.sheets[sheet.attrib['name']] = path
        self.strings = []
        for kind, path in paths.values():
            if kind == 'sharedStrings':
                self.strings = [rich_text(e) for e in ET.fromstring(archive.read(path))
                                if local(e.tag) == 'si']
                break

    def values(self, name):
        result = {}
        with self.archive.open(self.sheets[name]) as stream:
            for _, element in ET.iterparse(stream, events=('end',)):
                tag = local(element.tag)
                if tag == 'c':
                    kind = element.get('t', 'n')
                    v = child(element, 'v')
                    raw = v.text if v is not None else None
                    if kind == 'inlineStr':
                        value = ('text', rich_text(child(element, 'is')))
                    elif raw is None:
                        value = None
                    elif kind == 's':
                        value = ('text', self.strings[int(raw)])
                    elif kind == 'n':
                        value = ('number', Decimal(raw))
                    elif kind == 'str':
                        value = ('text', raw)
                    else:
                        value = (kind, raw)
                    if value is not None:
                        result[element.attrib['r']] = value
                    element.clear()
                elif tag == 'row':
                    element.clear()
        return result


def compare(first, second):
    count = 0
    with zipfile.ZipFile(first) as a, zipfile.ZipFile(second) as b:
        w1, w2 = Workbook(a), Workbook(b)
        for name in sorted(w1.sheets.keys() ^ w2.sheets.keys()):
            print(f'{name}: missing visible worksheet in file {2 if name in w1.sheets else 1}')
            count += 1
        same_strings = w1.strings == w2.strings
        for name in sorted(w1.sheets.keys() & w2.sheets.keys()):
            if same_strings and a.read(w1.sheets[name]) == b.read(w2.sheets[name]):
                print(f'[{name}] 0 differences (identical XML)')
                continue
            left, right = w1.values(name), w2.values(name)
            n = 0
            for address in dict.fromkeys((*left, *right)):
                x, y = left.get(address), right.get(address)
                if x != y:
                    print(f'{name}!{address}: {x[1] if x else None!r} -> {y[1] if y else None!r}')
                    n += 1
            print(f'[{name}] {n} differences')
            count += n
    return count


def main():
    parser = argparse.ArgumentParser(description='Compare stored values in visible Excel worksheets.')
    parser.add_argument('first')
    parser.add_argument('second')
    args = parser.parse_args()
    start = time.perf_counter()
    count = compare(args.first, args.second)
    print(f'Total differences: {count}; elapsed: {time.perf_counter() - start:.3f}s')
    return int(count != 0)


if __name__ == '__main__':
    raise SystemExit(main())
