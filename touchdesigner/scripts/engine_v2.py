"""Engine v2 (9 Dec): artistic revision of Design 2 after stage 2 (F65). Run in the Textport:

    exec(open('C:/Users/david/OneDrive/Desktop/Thesis/Codes/touchdesigner/scripts/engine_v2.py').read())

Three changes, the same for every condition (the controllers and every control-space result are
unchanged; F62-F66 and F65 describe engine v1, kept in the git history of design2_thesis.toe):
  1. COLOUR: palette shader v10 (palette_hue_v10.glsl). The halo hue and its saturation reach
     (almost) full strength at the emotion looks (palette about 0.25 / 0.75), not only at the
     extremes. The points of light stay white.
  2. SLOW BOTTOM: the particle flow (noise2 amplitude), the turning of the birth sphere (math1) and
     the slide of the field (drift_rate) are multiplied by
         k_low(speed) = LOW_FLOOR + (1 - LOW_FLOOR) * smoothstep((speed - LOW_A) / (LOW_B - LOW_A))
     so quiet, calm passages can almost stop. Unchanged from speed LOW_B up; the top (speed_top.py,
     3/4 from 0.7) is kept.
  3. TURBULENCE LAG: noise2 harmonic gain reads the turbulence through a Lag CHOP (turb_lag), so the
     folds follow phrases rather than every note attack. The lag is 0 while the reset is on, so every
     render starts from the same lag state (repeatability).
UNDO = True puts engine v1 back (speed_top expressions, drift rate, gain from ctrl, shader v9).
Save the .toe after running it.
"""

UNDO = False
SLOW_TOP = 0.25                      # as speed_top.py
LOW_FLOOR, LOW_A, LOW_B = 0.50, 0.18, 0.40   # 9 Dec: floor 0.03 -> 0.50 (halfway between v1 and the first v2)
TURB_LAG_UP, TURB_LAG_DOWN = 0.5, 1.5  # seconds
CODES = 'C:/Users/david/OneDrive/Desktop/Thesis/Codes'

root = op('/project1')
S = "(lambda u: u*u*(3-2*u))"
SPEED = "op('ctrl')['speed']"
K_TOP = "(1 - {:g} * {}(min(max(({} - 0.4) / 0.3, 0), 1)))".format(SLOW_TOP, S, SPEED)
K_LOW = "({:g} + {:g} * {}(min(max(({} - {:g}) / {:g}, 0), 1)))".format(
    LOW_FLOOR, 1 - LOW_FLOOR, S, SPEED, LOW_A, LOW_B - LOW_A)
AMP = ("(lambda g, s: 3 ** (2*s-1) / (1 + g + g*g + g*g*g))(me.par.gain.eval(), "
       "{}(min(max(({} - 0.1) / 0.8, 0), 1)))".format(S, SPEED))
ROT = "25 * 2 ** (2 * {} - 1) * 2 * op('ctrl')['drift']".format(SPEED)
RATE = "0.16 * op('ctrl')['drift']"
TURB_SRC = "op('ctrl')['turbulence']" if UNDO else "op('turb_lag')['turbulence']"
GAIN = "0.8 * {}(min(max(({} - 0.1) / 0.8, 0), 1))".format(S, TURB_SRC)


def set_expr(par, expr):
    par.expr = expr
    par.mode = ParMode.EXPRESSION


noise2, math1, rate_op = root.op('noise2'), root.op('math1'), root.op('drift_rate')
rate_par = [p for p in rate_op.pars() if p.mode == ParMode.EXPRESSION and 'drift' in p.expr]
assert rate_par, 'drift_rate: no expression with drift found'
rate_par = rate_par[0]

# 3. turbulence lag (created before the gain expression points at it)
lag = root.op('turb_lag')
if UNDO:
    set_expr(noise2.par.gain, GAIN)
    if lag is not None:
        lag.destroy()
else:
    if lag is None:
        lag = root.create(lagCHOP, 'turb_lag')
        lag.nodeX, lag.nodeY = root.op('ctrl').nodeX, root.op('ctrl').nodeY - 150
    lag.inputConnectors[0].connect(root.op('ctrl'))
    # lag 0 while the reset is on: the lag's state equals its input at the end of every reset, so two
    # renders of the same rows start from the same state (9 Dec: with a fixed lag the state left by the
    # previous run was not fully forgotten in the 10 s settle; renders differed by 0.0025 per frame)
    set_expr(lag.par.lag1, "0 if op('ctrl')['reset'] > 0.5 else {:g}".format(TURB_LAG_UP))
    set_expr(lag.par.lag2, "0 if op('ctrl')['reset'] > 0.5 else {:g}".format(TURB_LAG_DOWN))
    set_expr(noise2.par.gain, GAIN)

# 2. slow bottom (and the kept top)
set_expr(noise2.par.amp, AMP + ' * ' + K_TOP + ('' if UNDO else ' * ' + K_LOW))
set_expr(math1.par.gain, ROT + ' * ' + K_TOP + ('' if UNDO else ' * ' + K_LOW))
set_expr(rate_par, RATE + ('' if UNDO else ' * ' + K_LOW))

# 1. colour
shader = root.op('palette_shift_pixel')
shader.text = open(CODES + ('/touchdesigner/shaders/palette_hue_v9.glsl' if UNDO else '/touchdesigner/shaders/palette_hue_v10.glsl'), encoding='utf-8').read()

print('ENGINE', 'v1 (undo)' if UNDO else 'v2')
print('shader       :', shader.text.splitlines()[0])
print('noise2 gain  :', noise2.par.gain.expr)
print('noise2 amp   :', noise2.par.amp.expr[-120:])
print('math1 gain   :', math1.par.gain.expr[-120:])
print('drift rate   :', rate_op.name, rate_par.name, '=', rate_par.expr)
if not UNDO:
    print('turb_lag     :', lag.par.lag1.expr, '|', lag.par.lag2.expr, '| now', lag.par.lag1.eval(), lag.par.lag2.eval(), '| errors', lag.errors() or 'none')
    for s in (0.18, 0.225, 0.25, 0.30, 0.40):
        u = min(max((s - LOW_A) / (LOW_B - LOW_A), 0), 1)
        print('  speed %.2f -> k_low %.3f' % (s, LOW_FLOOR + (1 - LOW_FLOOR) * u * u * (3 - 2 * u)))
print('errors       :', [(o.name, o.errors()) for o in (noise2, math1, rate_op, shader, root.op('palette_shift')) if o.errors()])
