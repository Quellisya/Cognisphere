# Project-original A4 study; see the repository LICENSE.
"""A4 original city concept coordinates, metres. No asset or runtime dependency."""
import math as m
from hashlib import sha256

# Coast wall knots x -> y in metres; X east, Y north. Water is south.
COAST=[(-2600,-355),(-1250,-270),(-950,-420),(-770,-615),(-710,-760),(-655,-805),(-595,-612),(-475,-400),(-365,-255),(-215,-190),(-100,-205),(0,-169),(155,-207),(280,-255),(395,-415),(485,-405),(555,-595),(635,-545),(740,-430),(890,-360),(1100,-293),(2500,-325)]
ISLE=(308,-464,78,32)
VIEW={
'v04-arrival':((285,-2410,1440),(0,-5,28),42),
'v05-hero':((-390,-805,240),(22,70,47),38),
'v05-ai':((-235,-1230,555),(0,38,26),40),
'v06-ai':((-115,-365,66),(0,16,43),48),
'e17-detail':((237,54,10.3),(225,76.2,2.0),45),
'generic-detail':((106,-88,16),(100,-50,7.5),40),
'v05-generic':((-235,-1230,555),(0,38,26),40),
}
ANCHORS={'A podium':(0,0),'B west cape':(-655,-805),'C east hook':(555,-595),'D tide islet':(308,-464),'E fork saddle':(-480,280),'F east terrace':(225,75),'G Foldleaf':(100,-50)}
def sat(v):return min(1.,max(0.,v))
def sm(t):t=sat(t);return t*t*(3.-2*t)
def coast(x):
 for (a,b),(c,d) in zip(COAST,COAST[1:]):
  if x<=c:return b+(d-b)*sm((x-a)/(c-a))
 return COAST[-1][1]
def ga(x,y,px,py,sx,sy):return m.exp(-((x-px)/sx)**2-((y-py)/sy)**2)
def isle_term(x,y):
 cx,cy,rx,ry=ISLE;return 1.-((x-cx+.26*(y-cy))/rx)**2-((y-cy)/ry)**2
def height(x,y):
 d=y-coast(x)
 # Near-vertical sunken bay floor and a shallow intertidal shelf.
 if d<0:
  shelf=max(-36.,d*.22)
  isl=isle_term(x,y)
  return max(shelf,7.*isl) if isl>-.5 else shelf
 west=273*ga(x,y,-685,250,240,650)+150*ga(x,y,-495,315,140,335)+111*ga(x,y,-770,-470,165,250)
 east=183*ga(x,y,700,260,218,700)+76*ga(x,y,507,-355,80,220)
 back=93*ga(x,y,0,900,560,310)+110*ga(x,y,450,780,270,315)
 ridge=west+east+back
 detail=(m.sin(x*.031+y*.016)+.6*m.sin(-x*.073+y*.036)+.3*m.cos(x*.097+y*.029))
 ridge=max(0.,ridge+(5.+.047*ridge)*detail*sm((ridge-7)/45.))
 # Flat civic plain north of the bay, so the architecture partner's origin stays literal.
 flat=max(sm((abs(x)-285)/160),sm((y-240)/200),sm((-y-220)/120))
 return sm(d/58.)*(.35+ridge)*flat
def on_land(x,y):return y>=coast(x) or isle_term(x,y)>=0
def km(v):return v/1000.
