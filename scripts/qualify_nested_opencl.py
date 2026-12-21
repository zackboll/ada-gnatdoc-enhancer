#!/usr/bin/env python3
"""Qualify pristine GNATdoc 26 from the unchanged pinned OpenCL Ada tree."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import shutil

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, require, sorted_json


ROOT = Path(__file__).resolve().parents[1]
OPENCL = '610728ca84865e96f92fa5420e7414cd34aecffd'
EXPECTED = {'OpenCL.Results.Scalars': {'Scalars': 48, 'Value_Type': 47, 'Result': 52, 'Failed': 64},
            'OpenCL.Results.Sequences': {'Sequences': 90, 'Element': 88, 'Sequence': 89, 'Result': 95, 'Failed': 108}}


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def audit(root, site, native, schema):
    from html.parser import HTMLParser

    class Links(HTMLParser):
        def __init__(self, path):
            super().__init__()
            self.ids = set(); self.links = []
            self.feed(path.read_text()); self.close()

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if 'id' in attrs:
                require(attrs['id'] not in self.ids, 'duplicate id in rendered page')
                self.ids.add(attrs['id'])
            if tag == 'a' and attrs.get('class') == 'view-source':
                self.links.append(attrs['href'])

    from test_nested_packages import observed

    fresh = observed(site)
    require({k: (p.name, s) for k, (p, s) in native.items()} ==
            {k: (p.name, s) for k, (p, s) in fresh.items()}, 'native API inventory or snippet text changed')
    index = json.loads((site/'api/gnatdoc-search-index.json').read_bytes())['records']
    require(len(index) == 323 and len({r['href'] for r in index}) == 323, 'incorrect search inventory')
    for r in index:
        filename, _, anchor = r['href'].partition('#')
        owners = [k for k, (p, _) in native.items() if p.name == filename]
        require(len(owners) == 1 and (r['name'].rpartition('.')[0] if anchor else r['name']) == owners[0],
                'incorrect search owner')
        if anchor:
            require(native[owners[0]][1][anchor][0] == r['name'].rpartition('.')[2], 'incorrect search declaration')
    output = dict(search=dict(Counter(r['kind'] for r in index)))
    if not schema:
        return output
    view = json.loads((site/'api/presentation.json').read_bytes())['source_view']
    require(len(view['files']) == 17 and len(view.get('bodies', [])) == (11 if schema == 2 else 0),
            'wrong specification/implementation inventory')
    rendered_sources = {p.relative_to(site).as_posix() for p in (site/'api/source').rglob('*.html')}
    require(rendered_sources == {f['page'] for f in view['files'] + view.get('bodies', [])}, 'unexpected source page')
    source_paths = {f['source']: f['page'] for f in view['files'] + view.get('bodies', [])}
    source_docs = {f['source']: Links(site/f['page']) for f in view['files'] + view.get('bodies', [])}
    covered = set(); body_links = []; body_omissions = []; package_links = []; nested = {}
    for f in view['files']:
        text = (root/f['source']).read_text().splitlines()
        for scope in (f, *f.get('nested_packages', [])):
            pkg = scope['package']; page, sections = fresh[pkg]
            links = Links(page).links
            if pkg in EXPECTED:
                require(f['source'] == 'src/opencl-results.ads', 'incorrect enclosing specification')
                nested[pkg] = {}
            for e in scope['declarations']:
                name = e['name'].rpartition('.')[2]
                line = e['line']
                anchor = e['anchor']; kind = e['kind']
                require(e['name'] == (pkg + '.' + name if anchor else pkg), 'incorrect declaration owner')
                source_line = text[line-1]
                # Line text is validated independently of the enhancer's source walker.
                declaration = (re.escape(name) + r'\b' if kind == 'constant' else
                               r'(?:not\s+overriding\s+|overriding\s+)?' + kind + r'\s+' + re.escape(name) + r'\b')
                if kind == 'package':
                    declaration = r'package\s+' + re.escape(pkg if pkg not in EXPECTED else name) + r'\b'
                require(re.match(r'\s*' + declaration, source_line, re.I) is not None,
                        f'incorrect recorded line: {e["name"]} {line}: {source_line}')
                href = f['page'].removeprefix('api/') + f'#L{line}'
                require(href in links and f'L{line}' in source_docs[f['source']].ids,
                        'missing API-to-source link or line anchor')
                if anchor:
                    require(anchor in sections and sections[anchor][0] == name and (pkg, anchor) not in covered,
                            'incorrect declaration destination')
                    covered.add((pkg, anchor))
                else:
                    package_links.append(pkg)
                if pkg in EXPECTED:
                    nested[pkg][name] = line
                if 'body_line' in e:
                    body_url = source_paths[e['body_source']].removeprefix('api/') + f'#L{e["body_line"]}'
                    require(body_url in links and f'L{e["body_line"]}' in source_docs[e['body_source']].ids,
                            'missing API-to-body link or line anchor')
                    if anchor:
                        body_links.append(e)
                if 'body_omission' in e:
                    body_omissions.append(e)
    omitted = []
    for pkg, (_, sections) in native.items():
        for anchor, (name, code) in sections.items():
            if (pkg, anchor) in covered:
                continue
            if re.match(r'package\s+\w+\s+is\s+new\b', code, re.I):
                reason = 'generic package instantiation outside declaration source-link eligibility'
            elif re.match(r'\w+\s*:\s*constant\b', code, re.I):
                reason = 'constant outside the flat callable-owned constant projection'
            else:
                raise ValueError(f'unclassified native section: {pkg}.{name}')
            omitted.append(dict(package=pkg, declaration=name, anchor=anchor, reason=reason))
    require(nested == EXPECTED and len(covered) == 451 and len(omitted) == 50 and len(package_links) == 19,
            'incorrect nested ownership or specification destination counts')
    if schema == 2:
        require(len(body_links) == 38 and len(body_omissions) == 139, 'incorrect body destination counts')
    output.update(specifications=len(view['files']), bodies=len(view.get('bodies', [])), package_links=package_links,
                  specification_declaration_links=len(covered), declaration_omissions=omitted, nested=nested,
                  body_operation_links=body_links, body_operation_omissions=body_omissions)
    return output


def run(root, pristine, workspace):
    import sys

    sys.path.insert(0, str(ROOT/'tests'))
    from test_nested_packages import CONFIG, observed
    pin = module('pin_source_view', ROOT/'scripts/pin_source_view.py').pin
    workspace.mkdir(parents=True, exist_ok=False)
    # The work area contains only an exact copy of the acquired source specs and
    # bodies. No source, native template, or pristine output is rewritten.
    source = workspace/'authority'
    shutil.copytree(root/'src', source/'src')
    (source/'project.toml').write_text(CONFIG.replace('project = "Probe"', 'project = "opencl_ada"') +
                                      '\n[navigation]\nmode = "packages"\nresizable_sidebar = true\n')
    original = hashes(pristine)
    native = observed(pristine)
    require(len(native) == 19 and sum(len(s) for _, s in native.values()) == 501, 'incorrect native OpenCL inventory')
    report = dict(opencl_commit=OPENCL, native_package_pages=19, native_declaration_sections=501, profiles={})
    for schema in range(3):
        config_path = 'project.toml'
        if schema:
            evidence = source/f'pin{schema}.json'
            pin(source, config_path, pristine, evidence, schema)
            mode = 'public-specifications' + ('-and-bodies' if schema == 2 else '')
            text = (source/config_path).read_text() + (f'\n[source_view]\nschema_version = {schema}\nmode = "{mode}"\n'
                   f'native_manifest = "{evidence.name}"\nnative_manifest_sha256 = "{digest(evidence.read_bytes())}"\n')
            config_path = f'schema{schema}.toml'
            (source/config_path).write_text(text)
        config = load(source, config_path)
        loaded = snapshot(config, pristine)
        require(len(loaded.pages) == 19, 'inventory does not reconcile all native packages')
        require(enhance(config, pristine, dry_run=True)['mode'] == 'dry-run' and hashes(pristine) == original,
                'dry run changed pristine output')
        checks = []
        for pass_number in (1, 2):
            site = workspace/f'schema{schema}-{pass_number}'
            shutil.copytree(pristine, site)
            enhance(config, site)
            result = verify(config, site)
            before = hashes(site)
            require(enhance(config, site)['mode'] == 'verified' and hashes(site) == before,
                    'not byte-idempotent')
            checks.append(before)
        require(checks[0] == checks[1], 'nondeterministic regeneration')
        report['profiles'][schema] = dict(**audit(source, site, native, schema), counts=result,
                                          files_sha256=checks[0], deterministic=True, byte_idempotent=True)
    require(hashes(pristine) == original and hashes(source/'src') == hashes(root/'src'),
            'pinned input changed during qualification')
    (workspace/'qualification.json').write_text(sorted_json(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source-root', 'pristine', 'workspace'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.source_root.resolve(), args.pristine.resolve(), args.workspace.resolve())