"""Deterministic bounded dependency ordering. No execution of operations."""
def order(base,extras):
 if type(base) is not list or type(extras) is not list or len(base)+len(extras)>100:raise ValueError('scope')
 if any(type(x) is not str or not x for x in base):raise ValueError('base')
 if any(type(x) is not dict or set(x)!={'name','before','after'} or type(x['name']) is not str or not x['name'] or any(type(x[k]) is not list or any(type(y) is not str for y in x[k]) for k in ('before','after')) for x in extras):raise ValueError('extras')
 names=base+[x['name'] for x in extras]
 if len(set(names))!=len(names):raise ValueError('duplicates')
 edges=set(zip(base,base[1:]))
 for x in extras:
  edges.update((x['name'],v) for v in x['before']);edges.update((v,x['name']) for v in x['after'])
 if any(a not in names or b not in names or a==b for a,b in edges):raise ValueError('invalid edge')
 out=[];remaining=set(names)
 while remaining:
  choices=[n for n in names if n in remaining and not any(b==n and a in remaining for a,b in edges)]
  if not choices:raise ValueError('cycle')
  chosen=choices[0];out.append(chosen);remaining.remove(chosen)
 return out
