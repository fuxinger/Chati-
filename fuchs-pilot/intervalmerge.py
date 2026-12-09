"""Canonical integer coverage of half-open intervals, no scheduling side effects."""
def merge(intervals):
 if type(intervals) is not list or len(intervals)>10000 or any(type(p) is not list or len(p)!=2 or any(type(v) is not int for v in p) or p[0]>=p[1] for p in intervals):raise ValueError('intervals')
 out=[]
 for a,b in sorted(intervals):
  if out and a<=out[-1][1]:out[-1][1]=max(b,out[-1][1])
  else:out.append([a,b])
 return out
