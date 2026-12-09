"""Compare unordered string multisets including multiplicity (no side effects)."""
from collections import Counter
def equal(a,b):
 if any(type(x) is not list or len(x)>10000 or any(type(y) is not str for y in x) for x in (a,b)):raise ValueError('inputs')
 return Counter(a)==Counter(b)
