#!/usr/bin/env bash
set -euo pipefail
root="$1"
mkdir -p "$root"
export NETCDF=/usr WRF_DIR="$root/WRF" WRF_EM_CORE=1 WRF_NMM_CORE=0 WRFIO_NCD_LARGE_FILE_SUPPORT=1
git clone --depth 1 --branch v4.6.1 --recursive https://github.com/wrf-model/WRF.git "$WRF_DIR"
git clone --depth 1 --branch v4.6.0 https://github.com/wrf-model/WPS.git "$root/WPS"
# Parse the configure menu rather than assuming a fixed compiler option number.
python3 - "$root" <<'PY'
import os, pathlib, re, sys, pexpect
root=pathlib.Path(sys.argv[1])
for name in ['WRF','WPS']:
    os.chdir(root/name)
    if name=='WPS':
        # WPS checks only NETCDF/lib/libnetcdff.a; Ubuntu installs it in a
        # multiarch directory. Discover the runner's Fortran linker flags.
        import subprocess
        flibs=subprocess.check_output(['nf-config','--flibs'],text=True).split()
        if '-lnetcdff' not in flibs:
            raise RuntimeError('nf-config did not locate the NetCDF Fortran library')
        configure=pathlib.Path('configure')
        source=configure.read_text()
        original='if [ -f "$NETCDF/lib/libnetcdff.a" ] ; then\n    NETCDFF="-lnetcdff"\n  fi'
        if source.count(original)!=1:
            raise RuntimeError('Pinned WPS NetCDF library probe changed')
        import shlex
        flags=' '.join(x for x in flibs if x.startswith('-L') or x=='-lnetcdff')
        arg='-netcdff=$NETCDFF'
        if source.count(arg)!=1:
            raise RuntimeError('Pinned WPS NetCDF option changed')
        configure.write_text(source.replace(original,'NETCDFF='+shlex.quote(flags))
                             .replace(arg,'"-netcdff=$NETCDFF"'))
    args=['--build-grib2-libs'] if name=='WPS' else []
    p=pexpect.spawn('./configure',args,encoding='utf-8',timeout=1800)
    p.logfile=sys.stdout
    p.expect(r'Enter selection[^:]*:', timeout=120)
    lines=p.before.splitlines()
    if name=='WRF':
        candidates=[re.search(r'(\d+)\.\s*\(dmpar\)',line) for line in lines if 'GNU (gfortran/gcc)' in line and 'gfortran' in line]
    else:
        candidates=[re.search(r'^\s*(\d+)\.',line) for line in lines if 'gfortran' in line and re.search(r'\(serial\)',line)]
    choices=[m.group(1) for m in candidates if m]
    if not choices: raise RuntimeError('GNU configuration not found')
    p.sendline(choices[0])
    if name=='WRF':
        p.expect(r'Compile for nesting\?[^\r\n]*:', timeout=120)
        p.sendline('1')
    p.expect(pexpect.EOF)
    p.close()
    if p.exitstatus!=0:raise RuntimeError(name+' configuration failed')
    if name=='WRF':
        import subprocess
        subprocess.run(['./compile','-j','4','em_real'],check=True)
        for exe in ['main/wrf.exe','main/real.exe']:
            if not pathlib.Path(exe).is_file():raise RuntimeError('Missing '+exe)
    else:
        import subprocess
        subprocess.run(['./compile'],check=True)
        for exe in ['geogrid.exe','ungrib.exe','metgrid.exe']:
            if not pathlib.Path(exe).is_file():raise RuntimeError('Missing '+exe)
PY
