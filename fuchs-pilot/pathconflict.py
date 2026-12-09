"""Detect duplicate or file/directory-colliding relative artifact names; not an extractor."""
import re
def validate(paths):
 if type(paths) is not list or len(paths)>10000:raise ValueError('paths')
 seen=set();directories=set()
 for p in paths:
  if type(p) is not str or len(p)>512 or any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}',s) or s in ('.','..','.git') for s in p.split('/')):raise ValueError('path')
  parts=p.split('/');ancestors={'/'.join(parts[:i]) for i in range(1,len(parts))}
  if p in seen or p in directories or ancestors & seen:raise ValueError('collision')
  seen.add(p);directories.update(ancestors)
 return sorted(seen)
