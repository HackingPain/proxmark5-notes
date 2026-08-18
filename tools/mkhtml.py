#!/usr/bin/env python3
"""Render the Proxmark5 markdown docs to self-contained HTML pages.

Both documents are generated from their markdown, so the two formats cannot
drift apart. Screenshots are embedded as data URIs, so each page is a single
file that opens in any browser with nothing else present.

    python tools/mkhtml.py            # build both
    python tools/mkhtml.py runbook    # build one
"""
import base64, html, os, re, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, 'docs')
STYLE = open(os.path.join(HERE, 'shared-style.html'), encoding='utf-8').read()

DOCUMENTS = {
    'runbook': {
        'src': 'proxmark5-runbook.md',
        'out': 'proxmark5-runbook.html',
        'title': 'Proxmark5 Runbook',
        'eyebrow': 'Proxmark5 &nbsp;/&nbsp; operational reference',
    },
    'guide': {
        'src': 'proxmark5-beginners-guide.md',
        'out': 'proxmark5-beginners-guide.html',
        'title': "Proxmark5 Beginner's Guide",
        'eyebrow': 'Proxmark5 &nbsp;/&nbsp; from zero',
    },
}

EXTRA_CSS = """
<style>
  nav.toc { border: 1px solid var(--hairline-2); background: var(--surface); padding: 20px 24px; }
  nav.toc h2 { border: 0; padding: 0; margin-bottom: 12px; font-size: 1.1rem; }
  nav.toc ol { margin: 0; padding-left: 1.4em; columns: 2; column-gap: 34px; }
  @media (max-width: 620px) { nav.toc ol { columns: 1; } }
  nav.toc li { margin-bottom: 5px; font-family: var(--sans); font-size: 0.92rem; }
  nav.toc a { text-decoration: none; }
  nav.toc a:hover { text-decoration: underline; }
  h2 { scroll-margin-top: 16px; }
  .hazard { border: 2px solid var(--stop); background: var(--stop-wash);
            padding: 18px 20px; display: flex; flex-direction: column; gap: 10px; }
  .hazard p { max-width: none; }
  .intro { display: flex; flex-direction: column; gap: 16px; }
  section > ul, section > ol, .intro > ul, .intro > ol {
      margin: 0; padding-left: 1.3em; display: flex; flex-direction: column;
      gap: 8px; max-width: var(--measure); }
  section > ul li, section > ol li { line-height: 1.55; }
</style>
"""


def esc(t):
    return html.escape(t, quote=False)


def inline(t):
    """Inline markdown -> HTML. Code spans are tokenised first so their
    contents are never re-processed."""
    spans = []

    def stash(m):
        spans.append(esc(m.group(1)))
        return '\x00%d\x00' % (len(spans) - 1)

    t = re.sub(r'`([^`]+)`', stash, t)
    t = esc(t)
    t = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'(?<![*\w])\*([^*\n]+)\*(?!\*)', r'<i>\1</i>', t)
    return re.sub(r'\x00(\d+)\x00', lambda m: '<code>%s</code>' % spans[int(m.group(1))], t)


def slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:48]


def img_uri(path):
    with open(os.path.join(DOCS, path.replace('/', os.sep)), 'rb') as f:
        return 'data:image/png;base64,' + base64.b64encode(f.read()).decode('ascii')


def render(lines, indent='    '):
    """Convert a list of markdown lines to HTML blocks. Returns a list of strings."""
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]

        if ln.startswith('```'):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith('```'):
                buf.append(esc(lines[i])); i += 1
            i += 1
            out.append('%s<pre>%s</pre>' % (indent, '\n'.join(buf)))
            continue

        m = re.match(r'^### (.+)$', ln)
        if m:
            out.append('%s<h3>%s</h3>' % (indent, inline(m.group(1).strip())))
            i += 1
            continue

        if re.match(r'^-{3,}$', ln.strip()):
            i += 1
            continue

        m = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$', ln)
        if m:
            alt = m.group(1)
            out.append('%s<figure>' % indent)
            out.append('%s  <img src="%s" alt="%s">' % (indent, img_uri(m.group(2)), esc(alt)))
            out.append('%s  <figcaption>%s</figcaption>' % (indent, esc(alt)))
            out.append('%s</figure>' % indent)
            i += 1
            continue

        if ln.strip().startswith('|') and i + 1 < len(lines) and re.match(r'^\s*\|[\s:|-]+\|\s*$', lines[i + 1]):
            cells = lambda r: [c.strip() for c in r.strip().strip('|').split('|')]
            head = cells(ln)
            i += 2
            body = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                body.append(cells(lines[i])); i += 1
            out.append('%s<div class="scroller">' % indent)
            out.append('%s  <table>' % indent)
            if any(h for h in head):
                out.append('%s    <thead><tr>%s</tr></thead>' % (indent, ''.join('<th>%s</th>' % inline(c) for c in head)))
            out.append('%s    <tbody>' % indent)
            for r in body:
                out.append('%s      <tr>%s</tr>' % (indent, ''.join('<td>%s</td>' % inline(c) for c in r)))
            out.append('%s    </tbody>' % indent)
            out.append('%s  </table>' % indent)
            out.append('%s</div>' % indent)
            continue

        if ln.startswith('>'):
            buf = []
            while i < len(lines) and (lines[i].startswith('>') or
                                      (not lines[i].strip() and i + 1 < len(lines) and lines[i + 1].startswith('>'))):
                buf.append(re.sub(r'^>\s?', '', lines[i])); i += 1
            paras = [p.strip() for p in '\n'.join(buf).split('\n\n') if p.strip()]
            cls = 'hazard' if paras and paras[0].lstrip('*').lower().startswith('hazard') else 'note warn'
            out.append('%s<div class="%s">' % (indent, cls))
            for p in paras:
                out.append('%s  <p>%s</p>' % (indent, inline(' '.join(p.split('\n')))))
            out.append('%s</div>' % indent)
            continue

        if re.match(r'^\s*[-*] ', ln) or re.match(r'^\s*\d+\. ', ln):
            tag = 'ol' if re.match(r'^\s*\d+\. ', ln) else 'ul'
            items = []
            while i < len(lines):
                cur = lines[i]
                m2 = re.match(r'^\s*(?:[-*]|\d+\.) (.*)$', cur)
                if m2:
                    items.append([m2.group(1)]); i += 1
                elif cur.strip() and cur.startswith(('  ', '\t')) and items:
                    items[-1].append(cur.strip()); i += 1
                elif not cur.strip() and i + 1 < len(lines) and re.match(r'^\s*(?:[-*]|\d+\.) ', lines[i + 1]):
                    i += 1
                else:
                    break
            out.append('%s<%s>' % (indent, tag))
            for it in items:
                out.append('%s  <li>%s</li>' % (indent, inline(' '.join(it))))
            out.append('%s</%s>' % (indent, tag))
            continue

        if not ln.strip():
            i += 1
            continue

        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(
                r'^(#{2,3} |```|\||>|\s*[-*] |\s*\d+\. |!\[|-{3,}$)', lines[i]):
            buf.append(lines[i].strip()); i += 1
        if buf:
            out.append('%s<p>%s</p>' % (indent, inline(' '.join(buf))))

    return out


def build(key):
    cfg = DOCUMENTS[key]
    md = open(os.path.join(DOCS, cfg['src']), encoding='utf-8').read()

    m = re.match(r'^# (.+?)\n(.*?)(?=\n## )', md, re.S)
    intro_lines = m.group(2).split('\n')
    body_md = md[m.end():]

    # The artifact host supplies its own viewport meta, but a file handed around
    # on its own does not get one, and renders zoomed out on a phone. Harmless
    # duplicate when published, necessary when the file travels alone.
    page = ['<title>%s</title>' % esc(cfg['title']),
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            STYLE, EXTRA_CSS, '\n<div class="wrap">\n']
    page.append('  <header class="masthead">')
    page.append('    <p class="eyebrow">%s</p>' % cfg['eyebrow'])
    page.append('    <h1>%s</h1>' % esc(cfg['title']))
    page.append('  </header>\n')
    page.append('  <div class="intro">')
    page.extend(render(intro_lines, indent='    '))
    page.append('  </div>\n')

    # split into sections on h2
    chunks = re.split(r'^## ', body_md, flags=re.M)
    toc, sections = [], []
    for chunk in chunks:
        if not chunk.strip():
            continue
        head, _, rest = chunk.partition('\n')
        title = head.strip()
        sid = slug(title)
        toc.append((title, sid))
        sections.append('  <section id="%s">' % sid)
        sections.append('    <h2>%s</h2>' % inline(title))
        sections.extend(render(rest.split('\n')))
        sections.append('  </section>\n')

    page.append('  <nav class="toc">')
    page.append('    <h2>Contents</h2>')
    page.append('    <ol>')
    for t, s in toc:
        page.append('      <li><a href="#%s">%s</a></li>' % (s, esc(re.sub(r'^\d+\.\s*', '', t))))
    page.append('    </ol>')
    page.append('  </nav>\n')
    page.extend(sections)

    page.append('  <footer>')
    page.append('    <span>Proxmark5 Iceman Edition</span>')
    page.append('    <span>Runbook and beginner\'s guide are companions. Both generated from markdown.</span>')
    page.append('    <span>All testing performed on owned blank test cards.</span>')
    page.append('  </footer>\n')
    page.append('</div>')

    out = '\n'.join(page)
    open(os.path.join(DOCS, cfg['out']), 'w', encoding='utf-8') .write(out)
    print('%-38s %.2f MB  sections=%d' % (cfg['out'], len(out) / 1048576, len(toc)))


if __name__ == '__main__':
    targets = sys.argv[1:] or list(DOCUMENTS)
    for t in targets:
        build(t)
