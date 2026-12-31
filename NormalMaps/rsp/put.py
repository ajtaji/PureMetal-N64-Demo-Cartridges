#!/usr/bin/env python3
"""put.py - nm_light.n64rsp made from its parts: nm_light.txt with the four ordered blocks in their places.

  python -I put.py

unpack_in.s, reach_in.s, lit_in.s and out_in.s are the blocks as they are written: named values, one step after another.
tools/rsp_sched/vsched.py chooses their order and registers and writes unpack.s, reach.s, lit.s and out.s, for example
  NOVCO=1 python -I <tools>/rsp_sched/vsched.py lit_in.s lit.s --seconds 45 --jobs 26 --rounds 2
Then this program puts those into nm_light.txt. A change is made in the inputs or in nm_light.txt, never in nm_light.n64rsp.
"""
import os
import re

here = os.path.dirname(os.path.abspath(__file__))


def block(name):
    out = []
    for line in open(os.path.join(here, name + '.s'), encoding='utf-8'):
        if not line.strip():
            continue
        code, _, com = line.rstrip('\n').partition(';')
        com = re.sub(r'\s*@\S+', '', com).strip()
        code = '    ' + re.sub(r'\s+', ' ', code.strip())
        out.append((code.ljust(45) + '; ' + com) if com else code)
    return '\n'.join(out)


text = open(os.path.join(here, 'nm_light.txt'), encoding='utf-8').read()
text = text.replace('@@HEADER@@', open(os.path.join(here, 'header.txt'), encoding='utf-8').read().rstrip('\n'))
for name in ('unpack', 'reach', 'lit', 'out'):
    text = text.replace('@@' + name + '@@', block(name))
open(os.path.join(here, '..', 'nm_light.n64rsp'), 'w', encoding='utf-8', newline='\n').write(text)
print('nm_light.n64rsp: %d lines' % text.count('\n'))
