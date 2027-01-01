"""Proxy for a synchronous SRAM read. Characterize through dint, before SRAM_DOUT."""
import argparse
import json
import re
import subprocess
from sram_dout import root, get_inputs

# Model a single selected column. The 32x32 RF uses one copy per read.
# The equivalent number of cells is rows * words_per_row * 32.
shapes = {'RF': (32, 1), 'DR': (128, 8), 'IR': (256, 8)}


def deck(rows, mux, wire, enable):
    golden = (root/'sram_2_16_1_freepdk45.sp').read_text()
    bit = re.search(r'(?ims)^\.subckt cell_6t .*?^\.ends cell_6t', golden)[0]
    sa = (root/'sense_amp.sp').read_text()
    # 50 ps 30-70% input slew. The clock-to-decoded-enable budget is
    # explicit and not part of the SPICE simulation. t=1 ns is enable 50%.
    lines = ['OpenRAM single-column proxy', '.temp 25',
             '.include NMOS_VTG.inc', '.include PMOS_VTG.inc', bit, sa,
             'Vdd vdd 0 1.1', 'Vsel sel 0 PULSE(0 1.1 0.9375n 125p 125p 8n 20n)',
             'Vpre pre 0 PULSE(0 1.1 0.7n 50p 50p 8n 20n)',
             f'Ven en 0 PULSE(0 1.1 {enable}n 50p 50p 8n 20n)',
             '.options method=gear reltol=0.0002', '.tran 1p 5n 0 2p uic']
    for pol in (0, 1):
        a, b = ('l'+str(pol), 'r'+str(pol))
        falling, stable = (a,b) if not pol else (b,a)
        wl = 'wl'+str(pol)
        # Two inverter stages drive a row, including the access gate
        # capacitance of the other columns and lumped metal capacitance.
        nodes = ['sel', 'mid'+str(pol), wl]
        for i, size in enumerate((4, 16 if mux == 8 else 4)):
            for mos, v, w in [('p','vdd',180), ('n','0',90)]:
                lines.append(f'M{pol}_{i}{mos} {nodes[i+1]} {nodes[i]} {v} {v} {mos}mos_vtg w={w}n l=50n m={size}')
        lines += [f'Mrow{pol} 0 {wl} 0 0 nmos_vtg w=135n l=50n m={2*(32*mux-1)}',
                  f'Cwl{pol} {wl} 0 {32*mux*wire}f',
                  f'Xbit{pol} {a} {b} {wl} vdd 0 cell_6t',
                  f'.ic v(xbit{pol}.net10)={1.1*pol} v(xbit{pol}.net4)={1.1*(1-pol)}']
        for x in (a,b):
            # The off-row pass gates have the adverse stored polarity.
            lines += [f'Mpre{x} {x} pre vdd vdd pmos_vtg w=540n l=50n',
                      f'Moff{x} {x} 0 {"vdd" if x==falling else "0"} 0 nmos_vtg w=135n l=50n m={rows-1}',
                      f'C{x} {x} 0 {rows*wire}f']
            if mux > 1:
                lines += [f'Mmux{x} {x} vdd s{x} 0 nmos_vtg w=540n l=50n',
                          f'Mmuxp{x} {x} 0 s{x} vdd pmos_vtg w=1080n l=50n',
                          f'Cmux{x} s{x} 0 {0.6*(mux-1)}f']
        prefix = 's' if mux > 1 else ''
        lines += [f'Xsa{pol} {prefix}{a} {prefix}{b} q{pol} en vdd 0 sense_amp',
                  f'Cout{pol} q{pol} 0 5f',
                  f'Bdiff{pol} d{pol} 0 V=v({prefix}{stable})-v({prefix}{falling})',
                  f'.meas tran margin{pol} when v(d{pol})=0.12 rise=1 td=1n',
                  f'.meas tran valid{pol} find v(q{pol}) at=4.9n',
                  f'.meas tran diff{pol} find v(d{pol}) at={enable}n']
    lines += ['.meas tran read when v(xsa0.dint)=0.55 fall=1 td=1n',
              '.meas tran check when v(xsa1.net_1)=0.55 fall=1 td=1n',
              '.meas tran slew trig v(xsa0.dint) val=0.77 fall=1 td=1n targ v(xsa0.dint) val=0.33 fall=1 td=1n',
              '.end', '']
    return '\n'.join(lines)


def transient(exe, name, text):
    (root/(name+'.sp')).write_text(text)
    subprocess.run([exe, '-n', '-b', '-o', name+'.log', name+'.sp'], cwd=root,
                   check=True, stdout=subprocess.DEVNULL, timeout=90)
    log = (root/(name+'.log')).read_text(errors='replace')
    return {k:float(v) for k,v in re.findall(r'(?m)^(\w+)\s*=\s*([0-9.eE+-]+)', log)}


def characterize(exe, key, wire):
    rows, mux = shapes[key]
    name = key+str(round(wire*1000))
    initial = transient(exe, name+'_margin', deck(rows, mux, wire, 4))
    enable = max(initial['margin0'], initial['margin1'])*1e9 + 0.02
    data = transient(exe, name, deck(rows, mux, wire, enable))
    if not (min(data['diff0'],data['diff1']) >= 0.12 and
            data['valid0'] < 0.11 and data['valid1'] > 0.99):
        raise ValueError((key, data))
    ready = max(data['read']*1e9, data['check']*1e9, enable+0.05)
    if not 1 < enable < ready < 4.9:
        raise ValueError((key, enable, ready))
    return dict(rows=rows, mux=mux, wire_ff=wire, enable_ns=round(enable-1,6),
                clock_decode_ns=0.2, dint_slew_ns=round(data['slew']*1e9,6), read_ns=round(0.2+ready-1,6),
                min_diff_v=round(min(data['diff0'],data['diff1']),5))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--fetch', action='store_true')
    exe = get_inputs(p.parse_args().fetch)
    values = {str(w):{k:characterize(exe,k,w) for k in shapes} for w in (0.05,0.10,0.20)}
    (root/'array.json').write_text(json.dumps(values, indent=2)+'\n')
    print(values)
