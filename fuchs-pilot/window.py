"""Pure integer rolling-window admission simulation; no actual traffic or external effects."""
from collections import deque
def admit(timestamps,span,capacity):
 if type(timestamps) is not list or type(span) is not int or type(capacity) is not int or min(span,capacity)<1:raise ValueError('policy')
 active=deque();out=[];previous=-1
 for t in timestamps:
  if type(t) is not int or t<0 or t<previous:raise ValueError('timestamps')
  previous=t
  while active and active[0]<=t-span:active.popleft()
  allowed=len(active)<capacity;out.append(allowed)
  if allowed:active.append(t)
 return out
