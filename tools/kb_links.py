#!/usr/bin/env python3
"""All links of the repository: relative, existing target, exact case, anchor.  --web also fetches the external ones.

    python3 tools/kb_links.py [--web]

An external address that fails here may still work in a browser: some sites refuse scripts.
"""
import collections
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from kb_common import ROOT, prose, read
from kb_lint import slugs

os.chdir(ROOT)
files=[f for f in subprocess.run(['git','ls-files','-co','--exclude-standard'],capture_output=True,text=True).stdout.split('\n') if f and os.path.exists(f)]
known=set(files); dirs={os.path.dirname(f) for f in files}
bad=[]; web=collections.defaultdict(set); n=collections.Counter()
P=[re.compile(r'\]\(\s*<?((?:[^()\s<>]|\([^()\s]*\))+)>?(?:\s+"[^"]*")?\s*\)'),re.compile(r'<(?:img|a|source)\b[^>]*?\b(?:src|href)="([^"]+)"'),re.compile(r'^\[[^\]^]+\]:\s*(\S+)',re.M),re.compile(r'<(https?://[^>\s]+)>')]
for f in files:
    if not f.endswith('.md'): continue
    t=re.sub(r'(`+)(?:(?!\1).)+?\1','',prose(read(f)))
    for rx in P:
        for m in rx.finditer(t):
            u=m.group(1); line=t[:m.start()].count('\n')+1; w='%s:%d %s'%(f,line,u)
            if re.match(r'https?:',u):
                n['web']+=1; web[u.split('#')[0]].add(f)
                if 'amiga-os4-bootcamp' in u: bad.append('absolute link to this repo: '+w)
                continue
            if re.match(r'\w+:|/',u): bad.append('not relative: '+w); continue
            n['internal']+=1
            p,_,a=u.partition('#')
            d=os.path.normpath(os.path.join(os.path.dirname(f),p)) if p else f
            if d not in known and d not in dirs: bad.append('missing, wrong case or ignored: '+w)
            elif a and d.endswith('.md') and a not in slugs(read(d)): bad.append('no anchor: '+w)
print(dict(n),'unique web',len(web),'bad',len(bad)); print('\n'.join(bad))
if '--web' in sys.argv:
    def g(u):
        r=subprocess.run(['curl','-sLo','/dev/null','-m','25','--retry','1','-A','Mozilla/5.0','-w','%{http_code} %{url_effective}',u],capture_output=True,text=True).stdout
        return u,r
    with ThreadPoolExecutor(12) as ex: res=list(ex.map(g,sorted(web)))
    c=collections.Counter(r[:3] for _,r in res); print(c)
    for u,r in res:
        if r[:3]!='200': print(r[:3],u,'<-',', '.join(sorted(web[u])[:3]))
sys.exit(1 if bad else 0)
