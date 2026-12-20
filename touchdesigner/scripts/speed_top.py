"""Slow down only the top of the speed range (excited music), keep the calm end as it is.
Run in the TouchDesigner Textport:

    exec(open('C:/Users/david/OneDrive/Desktop/Thesis/Codes/touchdesigner/scripts/speed_top.py').read())

Why (6 Dec): at the nominal speed of the original timing the calm clip (speed about 0.2-0.35) looks
right, the excited one (speed about 0.6-0.8, Q1 / Q2 in A's mapping) looks right only at 3/4 speed.
So the flow of the particles (noise2 amplitude) and the turning of the birth sphere (math1) are
multiplied by
    k(speed) = 1 - SLOW_TOP * smoothstep((speed - 0.4) / 0.3)
k = 1 up to speed 0.4 (calm music: unchanged), 1 - SLOW_TOP from speed 0.7 up (excited music).
SLOW_TOP = 0.25 -> the excited end moves at 3/4. SLOW_TOP = 0 -> exactly as before (to undo).
Engine side only: the controllers' values and every control-space result stay as they are.
"""

SLOW_TOP = 0.25

K = ("(1 - {:g} * (lambda u: u*u*(3-2*u))(min(max((op('ctrl')['speed'] - 0.4) / 0.3, 0), 1)))"
     .format(SLOW_TOP))
AMP = ("(lambda g, s: 3 ** (2*s-1) / (1 + g + g*g + g*g*g))(me.par.gain.eval(), "
       "(lambda u: u*u*(3-2*u))(min(max((op('ctrl')['speed'] - 0.1) / 0.8, 0), 1)))")
ROT = "25 * 2 ** (2 * op('ctrl')['speed'] - 1) * 2 * op('ctrl')['drift']"

_amp = op('/project1/noise2').par.amp
_rot = op('/project1/math1').par.gain
_amp.expr = AMP + ' * ' + K
_amp.mode = ParMode.EXPRESSION
_rot.expr = ROT + ' * ' + K
_rot.mode = ParMode.EXPRESSION
print('SLOW_TOP', SLOW_TOP)
print('noise2 amp :', _amp.expr)
print('math1 gain :', _rot.expr)
print('now (current controls): amp', round(_amp.eval(), 4), '| rotation gain', round(_rot.eval(), 3))
for _s in (0.27, 0.5, 0.69, 0.79):
    _u = min(max((_s - 0.4) / 0.3, 0), 1)
    print('  speed %.2f -> k %.3f' % (_s, 1 - SLOW_TOP * _u * _u * (3 - 2 * _u)))
