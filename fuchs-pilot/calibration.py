"""Piecewise linear interpolation on integer calibration points, exact rational output."""
from fractions import Fraction
def calibrate(points,reading):
 if type(reading) is not int or type(points) is not list or len(points)<2:raise ValueError('calibration')
 if any(type(p) is not list or len(p)!=2 or any(type(v) is not int for v in p) for p in points):raise ValueError('points')
 if any(a[0]>=b[0] for a,b in zip(points,points[1:])):raise ValueError('order')
 if not points[0][0]<=reading<=points[-1][0]:raise ValueError('outside')
 for (x,y),(u,v) in zip(points,points[1:]):
  if x<=reading<=u:
   r=Fraction(y*(u-x)+(reading-x)*(v-y),u-x);return [r.numerator,r.denominator]
 raise AssertionError('unreachable')
