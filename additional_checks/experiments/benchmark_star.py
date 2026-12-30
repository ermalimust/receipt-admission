"""Time the complete S20-I batch. Windows reports separate process peaks."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent


def peak_mib(process):
    """Read the reported high-water mark of our completed child only."""
    if os.name!='nt':
        return ''
    import ctypes as ct
    from ctypes.wintypes import DWORD,HANDLE
    class Memory(ct.Structure):
        _fields_=[('cb',DWORD),('faults',DWORD),('peak_ws',ct.c_size_t),
                  ('remainder',ct.c_size_t*7)]
    read=ct.WinDLL('psapi').GetProcessMemoryInfo
    read.argtypes=(HANDLE,ct.POINTER(Memory),DWORD)
    info=Memory()
    info.cb=ct.sizeof(info)
    if not read(int(process._handle),ct.byref(info),info.cb) or not info.peak_ws:
        raise RuntimeError('No working-set peak on this platform.')
    return f'{info.peak_ws/2**20:.3f}'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--binary',type=Path,required=True)
    ap.add_argument('--repeats',type=int,default=3)
    ap.add_argument('--output',type=Path)
    args=ap.parse_args()
    command=[sys.executable,'-B',str(ROOT/'star.py'),'--binary',str(args.binary.resolve()),'--profile']
    rows=[['repeat','wall_s','python_peak_mib','cpp_peak_mib']]
    for k in range(1,args.repeats+1):
        start=time.perf_counter()
        with subprocess.Popen(command,stdout=subprocess.PIPE, text=True) as child:
            report=child.communicate()[0]
            seconds=time.perf_counter()-start
            if child.returncode:
                raise SystemExit('star.py failed')
            py=peak_mib(child)
        assert 'Verified feasible certificates 108 of 108 settings' in report
        cpp,=[x.split('=',1)[1] for x in report.splitlines() if x.startswith('cpp_peak_mib=')]
        row=[k,format(seconds,'.4f'),py,cpp]
        print(dict(zip(rows[0],row)),flush=True)
        rows.append(row)
    if args.output:
        with args.output.open('x',encoding='utf8',newline='') as f:
            csv.writer(f,lineterminator='\n').writerows(rows)


if __name__=='__main__':
    main()
