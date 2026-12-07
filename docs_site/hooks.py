# MkDocs hooks for the INDX Suite documentation site (mkdocs.yml, "hooks").
#
# The site is built from docs/ as it is. What lives outside docs/ is added at
# build time, so there is no second copy to maintain:
#
# - README.md becomes the pages under guide/. Every "## " chapter that the nav
#   in mkdocs.yml names as guide/<anchor>.md becomes a page of its own, with
#   its headings one level up; the rest of the README (the introduction and
#   the short chapters) is guide/index.md.
# - extensions/<name>/README.md becomes extensions/<name>/index.md, with the
#   pictures of its img folder.
# - Links are rewritten to match: ../README.md#anchor goes to the page that
#   holds the heading, a link to a file the site does not hold (an example
#   config, a CAD file, PATCH_NOTES.md) goes to the file on GitHub.
# - Heading anchors follow GitHub's rule, so the anchors the files use on
#   GitHub work here too (the second heading of the same text is -1 on
#   GitHub and _1 here; links to those are rewritten).
# - The release the site is built from goes into the header and the footer:
#   INDX_DOCS_RELEASE when set, else the newest v* tag git describes, else
#   the setup revision in macros/indx_setup.cfg.
# - The stylesheet, the fonts, the logo and the icon come from docs_site/ and
#   web/.
import glob
import os
import posixpath
import re
import subprocess
from urllib.parse import unquote

from mkdocs.exceptions import PluginError
from mkdocs.structure.files import File

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDE = 'guide'
LINK = re.compile(r'(\]\()([^)\s]+)((?:\s+"[^"]*")?\))')

_state = {}


def read(repo_path):
    with open(os.path.join(ROOT, *repo_path.split('/')), encoding='utf-8') as f:
        return f.read()


def slug(title):
    """GitHub's heading anchor, as tools/test_doc_links.py computes it."""
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title)
    t = t.replace('`', '').lower()
    t = re.sub(r'[^\w\- ]', '', t, flags=re.U)
    return t.replace(' ', '-')


def headings(text):
    """(line index, level, title, GitHub anchor) of every heading outside fenced code."""
    out = []
    seen = {}
    fence = False
    for i, line in enumerate(text.split('\n')):
        if line.strip().startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        m = re.match(r'^(#{1,6})\s+(.*?)\s*#*\s*$', line)
        if not m:
            continue
        s = slug(m.group(2))
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.append((i, len(m.group(1)), m.group(2), s if n == 0 else '%s-%d' % (s, n)))
    return out


def nav_uris(nav):
    for item in nav or []:
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            for v in item.values():
                if isinstance(v, str):
                    yield v
                else:
                    for u in nav_uris(v):
                        yield u


def site_uri(repo_path):
    """Where a file of the repository is in the site, or None."""
    if repo_path.startswith('docs/'):
        return repo_path[len('docs/'):]
    m = re.match(r'^extensions/([^/]+)/README\.md$', repo_path)
    if m:
        return 'extensions/%s/index.md' % m.group(1)
    if re.match(r'^extensions/[^/]+/img/[^/]+$', repo_path):
        return repo_path
    return None


def anchors(repo_path):
    """GitHub anchor -> (site page, anchor in that page) for a Markdown file."""
    cache = _state.setdefault('anchors', {})
    if repo_path in cache:
        return cache[repo_path]
    found = {}
    seen = {}
    if repo_path == 'README.md':
        page = GUIDE + '/index.md'
        for _i, level, title, gh in headings(read(repo_path)):
            own = level == 2 and gh in _state['chapters']
            if level <= 2:
                page = '%s/%s.md' % (GUIDE, gh) if own else GUIDE + '/index.md'
            s = slug(title)
            n = seen.get((page, s), 0)
            seen[(page, s)] = n + 1
            found[gh] = (page, '' if own else (s if n == 0 else '%s_%d' % (s, n)))
    else:
        page = site_uri(repo_path)
        for _i, _level, title, gh in headings(read(repo_path)):
            s = slug(title)
            n = seen.get(s, 0)
            seen[s] = n + 1
            found[gh] = (page, s if n == 0 else '%s_%d' % (s, n))
    cache[repo_path] = found
    return found


def resolve(target, src_repo, page_uri):
    """A link target written in src_repo, as it has to read in the site page page_uri."""
    if re.match(r'^[a-z][a-z0-9+.-]*:', target, flags=re.I):
        return target
    path, _, anchor = target.partition('#')
    repo = posixpath.normpath(posixpath.join(posixpath.dirname(src_repo), path)) if path else src_repo
    if repo.startswith('..'):
        return target
    here = posixpath.dirname(page_uri)
    # the file on disk: a link writes a space in a file name as %20
    full = os.path.join(ROOT, *unquote(repo).split('/'))
    if repo.endswith('.md') and os.path.isfile(full) and (repo == 'README.md' or site_uri(repo)):
        if anchor:
            hit = anchors(repo).get(anchor)
            if not hit:
                return target  # left as written: the build reports it
            uri, anchor = hit
        else:
            uri = GUIDE + '/index.md' if repo == 'README.md' else site_uri(repo)
        if uri == page_uri and (anchor or not path):
            return '#' + anchor
        return posixpath.relpath(uri, here or '.') + ('#' + anchor if anchor else '')
    uri = site_uri(repo)
    if uri and os.path.isfile(full):
        return posixpath.relpath(uri, here or '.') + ('#' + anchor if anchor else '')
    if os.path.exists(full):
        kind = 'tree' if os.path.isdir(full) else 'blob'
        return '%s/%s/%s/%s%s' % (_state['repo_url'], kind, _state['branch'], repo, '#' + anchor if anchor else '')
    return target


def rewrite(text, src_repo, page_uri):
    """text with every Markdown link outside code rewritten for the site."""
    out = []
    fence = False
    for line in text.split('\n'):
        if line.strip().startswith('```'):
            fence = not fence
        elif not fence and '](' in line:
            parts = re.split(r'(`[^`]*`)', line)
            for i in range(0, len(parts), 2):
                parts[i] = LINK.sub(lambda m: m.group(1) + resolve(m.group(2), src_repo, page_uri) + m.group(3), parts[i])
            line = ''.join(parts)
        out.append(line)
    return '\n'.join(out)


def promote(lines):
    """Chapter lines with every heading outside fenced code one level up."""
    out = []
    fence = False
    for line in lines:
        if line.strip().startswith('```'):
            fence = not fence
        elif not fence and re.match(r'^#{2,6}\s', line):
            line = line[1:]
        out.append(line)
    return out


def readme_pages():
    """site page -> Markdown, from README.md split at the chapters the nav names."""
    text = read('README.md')
    lines = text.split('\n')
    tops = [(i, gh) for i, level, _t, gh in headings(text) if level == 2]
    missing = sorted(_state['chapters'] - set(gh for _i, gh in tops))
    if missing:
        raise PluginError('mkdocs.yml names %s, and README.md has no "## " chapter with that anchor'
                          % ', '.join('%s/%s.md' % (GUIDE, m) for m in missing))
    pages = {}
    index = lines[:tops[0][0]] if tops else lines
    for k, (start, gh) in enumerate(tops):
        end = tops[k + 1][0] if k + 1 < len(tops) else len(lines)
        if gh in _state['chapters']:
            pages['%s/%s.md' % (GUIDE, gh)] = promote(lines[start:end])
        else:
            index = index + lines[start:end]
    pages[GUIDE + '/index.md'] = index
    return dict((uri, rewrite('\n'.join(body), 'README.md', uri)) for uri, body in pages.items())


def release():
    """The release the site is built from, as text for the header and footer."""
    env = os.environ.get('INDX_DOCS_RELEASE', '').strip()
    if env:
        return env
    try:
        r = subprocess.run(['git', '-C', ROOT, 'describe', '--tags', '--match', 'v*', '--long'],
                           capture_output=True, text=True, timeout=20)
        m = re.match(r'^(.*)-(\d+)-g([0-9a-f]+)$', r.stdout.strip()) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        m = None
    if m:
        tag, ahead, commit = m.group(1), int(m.group(2)), m.group(3)
        if not ahead:
            return tag
        return '%s and %d later change%s (%s)' % (tag, ahead, '' if ahead == 1 else 's', commit)
    m = re.search(r'^variable_rev:\s*(\d+)\s*$', read('macros/indx_setup.cfg'), flags=re.M)
    return 'beta %s' % m.group(1) if m else 'an unnamed build'


def on_config(config):
    _state.clear()
    _state['repo_url'] = (config.get('repo_url') or '').rstrip('/')
    _state['branch'] = config['extra'].get('source_branch', 'main')
    _state['chapters'] = set()
    for uri in nav_uris(config.get('nav')):
        m = re.match(r'^%s/([^/]+)\.md$' % GUIDE, uri)
        if m and m.group(1) != 'index':
            _state['chapters'].add(m.group(1))
    config['mdx_configs'].setdefault('toc', {})['slugify'] = lambda value, sep: slug(value)
    rel = release()
    config['extra']['release'] = rel
    config['copyright'] = 'Built from INDX Suite %s.' % rel
    return config


def on_files(files, config):
    made = _state['made'] = {}
    for uri, text in readme_pages().items():
        made[uri] = 'README.md'
        files.append(File.generated(config, uri, content=text))
    for path in sorted(glob.glob(os.path.join(ROOT, 'extensions', '*', 'README.md'))):
        repo = os.path.relpath(path, ROOT).replace('\\', '/')
        uri = site_uri(repo)
        made[uri] = repo
        files.append(File.generated(config, uri, content=rewrite(read(repo), repo, uri)))
    for path in sorted(glob.glob(os.path.join(ROOT, 'extensions', '*', 'img', '*'))):
        files.append(File.generated(config, os.path.relpath(path, ROOT).replace('\\', '/'), abs_src_path=path))
    static = [('docs_site/site.css', 'assets/indx/site.css'),
              ('web/img/indx-logo-color-on-dark.svg', 'assets/indx/logo.svg'),
              ('web/favicon.svg', 'assets/indx/favicon.svg')]
    for path in sorted(glob.glob(os.path.join(ROOT, 'web', 'fonts', '*.woff2'))):
        static.append(('web/fonts/' + os.path.basename(path), 'assets/indx/fonts/' + os.path.basename(path)))
    for repo, uri in static:
        files.append(File.generated(config, uri, abs_src_path=os.path.join(ROOT, *repo.split('/'))))
    return files


def on_page_markdown(markdown, page, config, files):
    uri = page.file.src_uri
    if uri in _state['made']:
        return markdown
    return rewrite(markdown, 'docs/' + uri, uri)
