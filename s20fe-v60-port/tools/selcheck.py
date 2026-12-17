#!/usr/bin/env python3
"""Find identifiers referenced in CIL files that are not declared in the combined set.
usage: selcheck.py <check1.cil,check2.cil> <all1.cil> <all2.cil> ..."""
import sys, re

DECL = {'type', 'typeattribute', 'class', 'common', 'role', 'user', 'sensitivity', 'category', 'boolean',
        'typealias', 'classpermission', 'classmap', 'macro', 'roleattribute', 'userattribute', 'tunable',
        'sensitivityalias', 'categoryalias', 'block', 'policycap', 'classpermissionset'}
KW = set('''allow auditallow dontaudit neverallow allowx typetransition typechange typemember typeattributeset
typealiasactual roletype roletransition roleallow userrole userlevel userrange context filecon genfscon portcon
netifcon nodecon fsuse sidcontext sid sidorder classorder sensitivityorder categoryorder sensitivitycategory
mlsconstrain constrain validatetrans mlsvalidatetrans defaultuser defaultrole defaulttype defaultrange
handleunknown mls ioctl self all not and or xor eq neq dom domby incomp range_to_range range low high low_high
glblub typeattributeset expandtypeattribute true false allow deny dir file any char blk sock pipe lnk
t1 t2 r1 r2 u1 u2 l1 l2 h1 h2 object_r booleanif tunableif in typepermissive typebounds rolebounds call
classcommon roleattributeset userattributeset categoryset sensitivityset pirqcon iomemcon ioportcon pcidevicecon
devicetreecon portcon tcp udp dccp sctp ipaddr process'''.split())

def toks(text):
    text = re.sub(r';[^\n]*', '', text)
    text = re.sub(r'"[^"]*"', ' ', text)
    return re.findall(r'[()]|[^\s()]+', text)

def stmts(tk):
    stack = [[]]
    for t in tk:
        if t == '(':
            stack.append([])
        elif t == ')':
            s = stack.pop(); stack[-1].append(s)
        else:
            stack[-1].append(t)
    return stack[0]

def flat(s):
    for x in s:
        if isinstance(x, list): yield from flat(x)
        else: yield x

declared = set(); perms = set()
def collect(st):
    for s in st:
        if not isinstance(s, list) or not s: continue
        h = s[0]
        if h in DECL and len(s) > 1 and isinstance(s[1], str):
            declared.add(s[1])
        if h in ('class', 'common', 'classmap'):
            perms.update(x for x in flat(s[2:]))
        if h == 'typeattributeset' and False: pass

parsed = {}
for f in sys.argv[2:]:
    parsed[f] = stmts(toks(open(f).read()))
    collect(parsed[f])

for f in sys.argv[1].split(','):
    st = parsed.get(f) or stmts(toks(open(f).read()))
    unknown = {}
    for s in st:
        if not isinstance(s, list) or not s: continue
        if s[0] in ('typeattributeset', 'allow', 'auditallow', 'dontaudit', 'neverallow', 'allowx',
                    'typetransition', 'typechange', 'typemember', 'roletype', 'typealiasactual', 'typepermissive',
                    'expandtypeattribute'):
            items = list(flat(s[1:]))
            if s[0] in ('allow', 'auditallow', 'dontaudit', 'neverallow'):
                items = list(flat(s[1:3])) + [x for x in (s[3] if len(s) > 3 and isinstance(s[3], list) else [])[:1] if isinstance(x, str)]
            if s[0] == 'typetransition':
                items = [x for x in s[1:] if isinstance(x, str)]
                if len(items) == 5: items = items[:3] + items[4:]  # skip filename
            for x in items:
                if x in KW or x in declared or x in perms or re.match(r'^[0-9]', x):
                    continue
                unknown.setdefault(x, s[0])
    print(f'== {f}: {len(unknown)} undeclared')
    for k, v in sorted(unknown.items()):
        print(f'  {k}  ({v})')
