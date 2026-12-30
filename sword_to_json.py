#!/usr/bin/env python3
"""Build strongs_data.json from a SWORD KJV-with-Strong's module (ot/nt .bzs .bzv .bzz, zText)
plus the Strong's Greek dictionary text.
  python3 sword_to_json.py --dir <folder with ot.bz* nt.bz*> --kjv-json kjv.json --dict strongs.txt -o strongs_data.json
--kjv-json supplies the chapter/verse counts (any plain KJV JSON with book/chapter/verse/text records)."""
import struct, zlib, glob, json, re, html, collections, argparse, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BOOKS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev").split()

def load(d, t):
    g = lambda ext: open(glob.glob(os.path.join(d, '*%s.%s' % (t, ext)))[0], 'rb').read()
    S, V, Z = g('bzs'), g('bzv'), g('bzz')
    blocks = [struct.unpack('<III', S[i:i+12]) for i in range(0, len(S), 12)]
    cache = {}
    def ent(i):
        b, o, s = struct.unpack('<IIH', V[i*10:i*10+10])
        if b not in cache:
            off, cs, us = blocks[b]; cache[b] = zlib.decompress(Z[off:off+cs])
        return cache[b][o:o+s].decode('utf8')
    return ent

W = re.compile(r'<w\b([^>]*)>(.*?)</w>', re.S)
def convert(raw):
    raw = re.sub(r'<note\b[^>]*?/>', '', raw)
    raw = re.sub(r'<note\b.*?</note>', '', raw, flags=re.S)
    def w(m):
        attrs, inner = m.groups()
        inner = re.sub(r'<[^>]*>', '', inner)
        lm = re.search(r'lemma="([^"]*)"', attrs)
        if not lm: return inner
        toks = lm.group(1).split()
        nums = [re.fullmatch(r'strong:([GH])0*(\d+)[a-z]?', x) for x in toks if x.startswith('strong:')]
        nums = [m_.group(1) + m_.group(2) for m_ in nums if m_]
        gr = [x.split(':', 1)[1] for x in toks if x.startswith('lemma.TR:')]
        out = inner
        for i, n in enumerate(nums):
            out += '<%s%s>' % (n, '|' + gr[i] if len(gr) == len(nums) else '')
        return out
    raw = W.sub(w, raw)
    raw = raw.replace('</title>', '</title> ')
    # drop every other tag, keep our <G..>/<H..> tags
    raw = re.sub(r'<(?![GH]\d)[^>]*>', '', raw)
    raw = html.unescape(raw).replace('¶', '')
    return re.sub(r'\s+', ' ', raw).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True); ap.add_argument('--kjv-json', required=True)
    ap.add_argument('--dict'); ap.add_argument('-o', '--out', default='strongs_data.json')
    a = ap.parse_args()
    st = collections.OrderedDict()
    for r in json.load(open(a.kjv_json, encoding='utf8'))['verses']:
        c = st.setdefault(r['book'], collections.OrderedDict()); c[r['chapter']] = max(c.get(r['chapter'], 0), r['verse'])
    verses = {}
    for t, bks in (('ot', range(1, 40)), ('nt', range(40, 67))):
        ent = load(a.dir, t); i = 2
        for b in bks:
            i += 1
            for ch, n in st[b].items():
                i += 1
                for v in range(1, n + 1):
                    verses['%s %d:%d' % (BOOKS[b-1], ch, v)] = convert(ent(i)); i += 1
    data = {'verses': verses}
    if a.dict:
        from strongs_txt_to_lex import parse
        data['lex'] = parse(a.dict)
    tagged = sum(1 for x in verses.values() if re.search(r'<[GH]\d', x))
    print('%d verses, %d with Strong\'s numbers, %d lexicon entries' % (len(verses), tagged, len(data.get('lex', {}))))
    json.dump(data, open(a.out, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
main()
