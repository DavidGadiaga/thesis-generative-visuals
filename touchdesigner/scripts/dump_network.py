"""Write the whole network of the open TouchDesigner project to a JSON file, to compare two versions
of Design 2 (the original and design2_thesis) parameter by parameter. Run in the Textport:

    exec(open('C:/Users/david/OneDrive/Desktop/Thesis/Codes/touchdesigner/scripts/dump_network.py').read())

Output: Codes/runs/td_dump_<project name>.json. Read-only: it changes nothing in the project.
For every operator under /project1: type, inputs, lock, every parameter (value, or expression and
its current value, or export / bind), CHOP channel values, DAT text (shaders, scripts).
"""

import json

_ROOT = 'C:/Users/david/OneDrive/Desktop/Thesis/Codes/runs/'
_out = _ROOT + 'td_dump_' + project.name.replace(' ', '_') + '.json'
_data = {'project': project.name, 'folder': project.folder, 'cookRate': project.cookRate,
         'realTime': project.realTime, 'ops': {}}
for _o in op('/project1').findChildren(depth=None):
    _pars = {}
    for _p in _o.pars():
        try:
            if _p.mode == ParMode.EXPRESSION:
                _v = {'expr': _p.expr, 'val': str(_p.eval())}
            elif _p.mode == ParMode.EXPORT:
                _v = {'export': str(_p.exportOP.path if _p.exportOP else '')}
            elif _p.mode == ParMode.BIND:
                _v = {'bind': _p.bindExpr, 'val': str(_p.eval())}
            else:
                _v = str(_p.eval())
        except Exception as _e:
            _v = 'ERROR ' + str(_e)
        _pars[_p.name] = _v
    _entry = {'type': _o.OPType, 'inputs': [_i.path for _i in _o.inputs], 'pars': _pars}
    try:
        _entry['lock'] = bool(_o.lock)
    except Exception:
        pass
    if _o.isCHOP:
        try:
            _entry['chans'] = {_c.name: round(float(_c.eval()), 6) for _c in _o.chans()[:40]}
        except Exception as _e:
            _entry['chans'] = 'ERROR ' + str(_e)
    if _o.isDAT:
        try:
            _entry['text'] = _o.text[:30000]
        except Exception:
            pass
    _data['ops'][_o.path] = _entry
with open(_out, 'w', encoding='utf-8') as _f:
    json.dump(_data, _f, indent=1)
print('saved', _out, '|', len(_data['ops']), 'operators')
