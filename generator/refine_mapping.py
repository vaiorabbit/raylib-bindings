# Converts the raw mapping tables produced by generate_initial_mapping.cmd
# into the files consumed by the generators (replaces the manual editing step).
#
#   python refine_mapping.py [--check]
#
#   raylib_cindex_mapping.json.raw -> raylib_cindex_mapping.json (validated, copied as is)
#   raylib_define_mapping.json.raw -> raylib_define_mapping.json (values made Ruby-safe)
#
# Define value rules:
#   "..." (string literal)    : kept as is
#   integer / hex literal     : quoted string ("0x2802", "64"), C suffixes removed
#   float literal             : quoted string, 'f' suffix removed ("0.05")
#   anything else (empty, expressions, function-like macros, aliases, ...) : null
#   names in NULLED_DEFINES   : always null (already provided by hand-written helpers)
#
# Entries that were not present in the previous raylib_define_mapping.json are
# reported on stderr so that they can be reviewed.

import json
import re
import shutil
import sys

CINDEX_RAW = 'raylib_cindex_mapping.json.raw'
CINDEX_OUT = 'raylib_cindex_mapping.json'
DEFINE_RAW = 'raylib_define_mapping.json.raw'
DEFINE_OUT = 'raylib_define_mapping.json'

NULLED_DEFINES = {'PI', 'PHYSAC_PI'}

RE_ENTRY = re.compile(r'^\s*[{,]?\s*("(?:[^"\\]|\\.)*")\s*:\s?(.*?)\s*$')
RE_STRING = re.compile(r'^"(?:[^"\\]|\\.)*"$')
RE_INT = re.compile(r'^([+-]?(?:0[xX][0-9a-fA-F]+|\d+))[uUlL]*$')
RE_FLOAT = re.compile(r'^([+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?)[fF]?$')


def refine_value(name, raw):
    if name in NULLED_DEFINES:
        return None
    if RE_STRING.match(raw):
        return json.loads(raw)
    m = RE_INT.match(raw) or RE_FLOAT.match(raw)
    if m:
        return m.group(1)
    return None


def parse_raw_defines(path):
    entries = []
    with open(path, encoding='utf-8') as f:
        for lineno, line in enumerate(f, 1):
            if line.strip() in ('', '{', '}'):
                continue
            m = RE_ENTRY.match(line)
            if not m:
                raise ValueError('%s:%d: unrecognized line: %r' % (path, lineno, line))
            entries.append((json.loads(m.group(1)), m.group(2)))
    return entries


def load_previous(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def refine_defines(check_only):
    previous = load_previous(DEFINE_OUT)
    entries = parse_raw_defines(DEFINE_RAW)

    refined = []
    seen = set()
    for name, raw in entries:
        if name in seen:
            raise ValueError('duplicated macro: %s' % name)
        seen.add(name)
        value = refine_value(name, raw)
        refined.append((name, value))
        if previous is not None and name not in previous:
            print('[NEW] %s : %s -> %s' % (name, raw, json.dumps(value)), file=sys.stderr)
    if previous is not None:
        for name in previous:
            if name not in seen:
                print('[REMOVED] %s' % name, file=sys.stderr)

    lines = []
    for i, (name, value) in enumerate(refined):
        lines.append('%s"%s" : %s' % ('      ' if i == 0 else '    , ', name, json.dumps(value)))
    text = '{\n' + '\n'.join(lines) + '\n}\n'
    json.loads(text)  # sanity check

    if not check_only:
        with open(DEFINE_OUT, 'w', encoding='utf-8') as f:
            f.write(text)
    return text


def refine_cindex(check_only):
    with open(CINDEX_RAW, encoding='utf-8') as f:
        json.load(f)
    if not check_only:
        shutil.copyfile(CINDEX_RAW, CINDEX_OUT)


if __name__ == '__main__':
    check_only = '--check' in sys.argv[1:]
    refine_cindex(check_only)
    refine_defines(check_only)
