"""Frame-locked playback and rendering for stage 2. Run inside TouchDesigner, in the Textport:

    exec(open('C:/Users/david/OneDrive/Desktop/Thesis/Codes/touchdesigner/scripts/setup_playback.py').read())

Safe to run again: it rebuilds its own pieces. It does not change the look of Design 2.

Python (stage2.Stage.render) writes one version to runs/stage2_play.tsv, one row per frame:
the 7 controls + reset + rec. The first rows reset Design 2 (reset 1) and let the first look settle
with the field still (drift 0); the rows with rec 1 are the clip. runs/stage2_play_out.txt gives the
movie file to write. /load reads both, /start <run> plays them.

  play_table   the rows of one version
  play_state   start (frame at which playback started), playing (0 / 1), run
  play_out     the row of the current frame: TouchDesigner frame k after the start shows row k
  ctrl_switch  ctrl reads OSC (playing 0: live use) or play_out (playing 1)
  reset        the reset toggles of drift_speed, speed1, feedback1, feedback2 read ctrl['reset'], so
               the reset comes from OSC live and from the rows in playback; the two cache5 inside
               rgbaDelay / rgbaDelay1 evaluate in tscript, so play_frames sets their reset every frame
  rec_out      Movie File Out on transform1 (the final image): records while playing and rec = 1,
               Motion JPEG .mov (H.264 is not written by the Non-Commercial licence; ffmpeg converts)
  play_exec    /load -> read the files; /start <run> -> playing 1; /start 0 -> stop
  play_frames  every frame: the caches' reset; stops by itself after the last row and writes one line
               to runs/play_log.tsv: run, frames, seconds, how it ended
It also removes the earlier test helpers (tmp_probe, tmp_mov, snap_exec, snap_frames) and sets the
timing of the original patch (22 Oct): cook rate 60, Realtime off. The particle loop works per frame,
the field and the rotation per second: the look of Design 2 depends on this ratio (6 Dec). Realtime
off = every frame is computed; the rows are written at 60 per second.
"""

P = '/project1'
ROOT = 'C:/Users/david/OneDrive/Desktop/Thesis/Codes'
CONTROLS = ('density', 'speed', 'turbulence', 'palette', 'deformation', 'feedback', 'drift')
COLUMNS = CONTROLS + ('reset', 'rec')
RESETS = ('drift_speed', 'speed1', 'feedback1', 'feedback2')        # Python expressions
CACHES = ('rgbaDelay/cache5', 'rgbaDelay1/cache5')                   # tscript components: set by script
root = op(P)


def fresh(optype, name, dx, dy):
    old = root.op(name)
    if old is not None:
        old.destroy()
    new = root.create(optype, name)
    new.nodeX, new.nodeY = root.op('ctrl').nodeX + dx, root.op('ctrl').nodeY + dy
    return new


def blocks(chop, n):
    """Constant CHOP: make room for n constants (sequence of parameters in recent builds)."""
    try:
        chop.seq.const.numBlocks = n
    except Exception:
        pass


def expression(par, text):
    par.expr = text
    par.mode = ParMode.EXPRESSION


for name in ('tmp_probe', 'tmp_mov', 'snap_exec', 'snap_frames'):
    if root.op(name) is not None:
        root.op(name).destroy()
project.cookRate = 60
project.realTime = False

table = fresh(tableDAT, 'play_table', -400, -300)
table.text = '\t'.join(COLUMNS) + '\n' + '\t'.join(['0.5'] * len(CONTROLS) + ['0', '0']) + '\n'

state = fresh(constantCHOP, 'play_state', -400, -450)
blocks(state, 3)
for i, name in enumerate(('start', 'playing', 'run')):
    setattr(state.par, 'const%dname' % i, name)
    getattr(state.par, 'const%dvalue' % i).val = 0

out = fresh(constantCHOP, 'play_out', -200, -300)
blocks(out, len(COLUMNS))
ROW = ("float(op('play_table')[min(max(int(absTime.frame - op('play_state')['start']), 0) + 1, "
       "op('play_table').numRows - 1), 'NAME'].val)")
for i, name in enumerate(COLUMNS):
    setattr(out.par, 'const%dname' % i, name)
    expression(getattr(out.par, 'const%dvalue' % i), ROW.replace('NAME', name))

switch = fresh(switchCHOP, 'ctrl_switch', -150, -150)
switch.inputConnectors[0].connect(root.op('oscin1'))
switch.inputConnectors[1].connect(out)
expression(switch.par.index, "int(op('play_state')['playing'])")
root.op('ctrl').inputConnectors[0].connect(switch)

for name in RESETS:
    expression(root.op(name).par.reset, "(op('/project1/ctrl')['reset'] or 0) > 0.5")
for name in CACHES:
    root.op(name).par.reset.mode = ParMode.CONSTANT
    root.op(name).par.reset = False

rec = fresh(moviefileoutTOP, 'rec_out', 250, -150)
rec.inputConnectors[0].connect(root.op('transform1'))
rec.nodeX, rec.nodeY = root.op('transform1').nodeX + 200, root.op('transform1').nodeY - 150
for par, value in (('type', 'movie'), ('videocodec', 'mjpa')):
    try:
        setattr(rec.par, par, value)
    except Exception as e:
        print('rec_out', par, value, 'not accepted:', e, getattr(rec.par, par).menuNames)
rec.par.file = ROOT + '/runs/render_check.mov'
expression(rec.par.record, "op('/project1/play_state')['playing'] > 0.5 and op('/project1/play_out')['rec'] > 0.5")

FINISH = """
import time

def finish(how):
    s = op('/project1/play_state')
    if s['playing'] < 0.5:
        return
    frames = int(absTime.frame - s['start'])
    secs = time.time() - op('/project1/play_exec').fetch('wall0', time.time())
    s.par.const1value = 0
    with open('ROOT/runs/play_log.tsv', 'a') as f:
        f.write('%d\\t%d\\t%.3f\\t%s\\n' % (int(s['run']), frames, secs, how))
"""

exe = fresh(chopexecuteDAT, 'play_exec', -400, -600)
exe.par.chop = P + '/oscin1'
exe.par.channel = 'start load'
for flag in ('offtoon', 'whileon', 'ontooff', 'whileoff'):
    setattr(exe.par, flag, False)
exe.par.valuechange = True
exe.text = (FINISH + """
def onValueChange(channel, sampleIndex, val, prev):
    s = op('/project1/play_state')
    if channel.name == 'load' and val > 0:
        with open('ROOT/runs/stage2_play.tsv') as f:
            op('/project1/play_table').text = f.read()
        with open('ROOT/runs/stage2_play_out.txt') as f:
            op('/project1/rec_out').par.file = f.read().strip()
    elif channel.name == 'start':
        if val > 0:
            s.par.const0value = absTime.frame
            s.par.const2value = int(val)
            s.par.const1value = 1
            me.store('wall0', time.time())
        else:
            finish('stopped')
    return
""").replace('ROOT', ROOT)

frames = fresh(executeDAT, 'play_frames', -200, -600)
frames.par.framestart = True
frames.text = (FINISH + """
CACHES = ('/project1/rgbaDelay/cache5', '/project1/rgbaDelay1/cache5')

def onFrameStart(frame):
    reset = (op('/project1/ctrl')['reset'] or 0) > 0.5     # the caches evaluate in tscript: set here
    for path in CACHES:
        if op(path).par.reset.eval() != reset:
            op(path).par.reset = reset
    s = op('/project1/play_state')
    if s['playing'] > 0.5 and absTime.frame - s['start'] >= op('/project1/play_table').numRows - 1:
        finish('done')
    return
""").replace('ROOT', ROOT)

print('cook rate', project.cookRate, '| realtime', project.realTime)
print('ctrl reads', [i.name for i in root.op('ctrl').inputs], '->', [c.name for c in root.op('ctrl').chans()])
print('play_out', [(c.name, round(c.eval(), 3)) for c in out.chans()])
print('resets read ctrl', all('ctrl' in root.op(n).par.reset.expr for n in RESETS),
      '| caches constant', all(root.op(n).par.reset.mode == ParMode.CONSTANT for n in CACHES))
print('rec_out', rec.par.type.eval(), rec.par.videocodec.eval(), rec.par.record.eval())
print('errors', [(o.name, o.errors()) for o in (table, state, out, switch, rec, exe, frames) if o.errors()])
