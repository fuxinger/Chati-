"""One pinned source inventory for multiple queries; preserve every query association.
No claim that a matching source supports any particular answer."""
import re

def group(rows):
 if type(rows) is not list or len(rows)>20:raise ValueError('rows')
 sources={};count=0
 for i,row in enumerate(rows):
  if type(row) is not dict or type(row.get('query')) is not str or type(row.get('hits')) is not list or len(row['hits'])>3:raise ValueError('query results')
  seen=set()
  for h in row['hits']:
   if type(h) is not dict or set(h)!={'path','blob','sha256'} or any(type(h[k]) is not str for k in h) or not re.fullmatch('[0-9a-f]{40}',h['blob']) or not re.fullmatch('[0-9a-f]{64}',h['sha256']):raise ValueError('source identity')
   path=h['path']
   if not path or path in seen or path.startswith('/') or '\\' in path or any(x in ('','.','..','.git') for x in path.split('/')):raise ValueError('source path')
   seen.add(path);count+=1
   if path not in sources:sources[path]={**h,'queries':[]}
   s=sources[path]
   if s['blob']!=h['blob'] or s['sha256']!=h['sha256']:raise ValueError('conflicting source identity')
   s['queries'].append({'index':i,'query':row['query']})
 return {'sources':list(sources.values()),'unique_sources':len(sources),'hit_occurrences':count,'repeated_hits':count-len(sources),'no_answer_queries':[i for i,r in enumerate(rows) if not r['hits']]}
