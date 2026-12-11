#!/usr/bin/env python3
"""Atlas WRF-ARW pilot: run real WPS/WRF on Linux, never synthesize fields.
Requires compiled WRF/WPS, WPS_GEOG, Python 3 and local GFS GRIB2 input.
Run in a new directory with adequate disk/RAM. No Android dependencies.
"""
import argparse, datetime as dt, pathlib as P, subprocess, shutil, os
def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--wps',required=True,type=P.Path)
    p.add_argument('--wrf',required=True,type=P.Path,help='WRF installation root')
    p.add_argument('--geog',required=True,type=P.Path)
    p.add_argument('--grib',required=True,type=P.Path,help='Directory with gfs.tHHz.pgrb2.0p25.fNNN files')
    p.add_argument('--run',required=True,help='UTC YYYYMMDDHH')
    p.add_argument('--work',required=True,type=P.Path)
    p.add_argument('--hours',type=int,choices=[3,6,12,24,48],default=24)
    p.add_argument('--ranks',type=int,default=2)
    p.add_argument('--domain',choices=['pilot','turkiye'],default='pilot',help='Independent full-Turkey 3 km nest or original pilot')
    p.add_argument('--checkpoint-at',type=int,default=0)
    p.add_argument('--resume-from',type=int,default=0)
    p.add_argument('--intermediate',type=P.Path,help='Validated WPS FILE:YYYY-MM-DD_HH inputs instead of GFS GRIB')
    p.add_argument('--prepare-only',action='store_true')
    return p.parse_args()
def link(src,dst):
    if dst.exists() or dst.is_symlink(): raise FileExistsError(dst)
    dst.symlink_to(src.resolve())
def run_cmd(cmd,cwd,log):
    with (cwd/log).open('w') as f:
        subprocess.run([str(x) for x in cmd],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True)
def main():
    a=parse(); start=dt.datetime.strptime(a.run,'%Y%m%d%H'); end=start+dt.timedelta(hours=a.hours)
    if start.hour not in (0,6,12,18) or not 1<=a.ranks<=32: raise ValueError('Invalid run or rank count')
    if a.checkpoint_at and a.resume_from or not all(0 <= h < a.hours for h in (a.resume_from,a.checkpoint_at)):
        raise ValueError('Invalid checkpoint/restart lead')
    work=a.work.resolve(); out=work/'run'
    prefix=['mpirun','-np',str(a.ranks)] if a.ranks>1 else []
    if a.resume_from:
        import re
        midpoint=start+dt.timedelta(hours=a.resume_from)
        tag=midpoint.strftime('%Y-%m-%d_%H:%M:%S')
        for path in [out/'wrf.exe',out/'wrfbdy_d01',*(out/f'wrfrst_d0{d}_{tag}' for d in (1,2))]:
            if not path.is_file() or not path.stat().st_size: raise RuntimeError(f'Missing restart artifact: {path.name}')
        nml=out/'namelist.input'; s=nml.read_text()
        def setting(k,v):
            nonlocal s
            s,n=re.subn(r'\b'+k+r'[ \t]*=[ \t]*[^\n]*?(?=,[ \t]*[a-z_]+[ \t]*=|\n)',k+' = '+v,s,count=1)
            if n!=1: raise RuntimeError(f'Missing WRF setting: {k}')
        for k in ('year','month','day','hour'):
            v=getattr(midpoint,k);setting('start_'+k,f'{v},{v},')
        setting('run_hours',str(a.hours-a.resume_from))
        setting('restart','.true.')
        setting('restart_interval','1440')
        nml.write_text(s)
        integrate(out,prefix,end)
        return
    wps,wrf,geo,grib=(x.resolve() for x in (a.wps,a.wrf,a.geog,a.grib)); work=a.work.resolve()
    inputs=[grib/f'gfs.t{start.hour:02d}z.pgrb2.0p25.f{h:03d}' for h in range(0,a.hours+1,3)]
    if a.intermediate:
        inputs=[a.intermediate.resolve()/('FILE:'+(start+dt.timedelta(hours=h)).strftime('%Y-%m-%d_%H')) for h in range(0,a.hours+1,3)]
    needed=[wps/x for x in ('geogrid.exe','ungrib.exe','metgrid.exe','geogrid/GEOGRID.TBL','metgrid/METGRID.TBL','ungrib/Variable_Tables/Vtable.GFS','link_grib.csh')]+[wrf/'run'/x for x in ('real.exe','wrf.exe')]+inputs
    missing=[str(x) for x in needed if not x.is_file() or x.stat().st_size==0]
    if missing or not geo.is_dir(): raise SystemExit('Missing prerequisite: '+', '.join(missing or [str(geo)]))
    if a.ranks>1 and not shutil.which('mpirun'): raise SystemExit('MPI launcher missing')
    # Nest spans 220 x 130 parent intervals, with ten parent grid points as margin.
    # Original pilot remains the default; these dimensions apply only to Turkey HD.
    ni,nj,istart,jstart=(661,391,11,11) if a.domain=='turkiye' else (163,163,75,65)
    assert (ni-1)%3==0 and (nj-1)%3==0
    assert istart+(ni-1)//3<=241-10 and jstart+(nj-1)//3<=151-10
    work.mkdir(parents=True,exist_ok=False); pre=work/'wps'; out=work/'run'; pre.mkdir();out.mkdir()
    for x in ('geogrid.exe','ungrib.exe','metgrid.exe','geogrid','metgrid','link_grib.csh'):
        link(wps/x,pre/x)
    link(wps/'ungrib/Variable_Tables/Vtable.GFS',pre/'Vtable')
    for x in (wrf/'run').iterdir():
        if x.name.startswith(('namelist.','wrfout','wrfrst','wrfinput','wrfbdy','rsl.','met_em')):continue
        if x.is_file():link(x,out/x.name)
    dates=lambda d:d.strftime('%Y-%m-%d_%H:%M:%S')
    quoted=lambda d: "'"+dates(d)+"', '"+dates(d)+"',"
    (pre/'namelist.wps').write_text(f"""&share
 wrf_core = 'ARW', max_dom = 2,
 start_date = {quoted(start)}
 end_date = {quoted(end)}
 interval_seconds = 10800, io_form_geogrid = 2,
/
&geogrid
 parent_id = 1,1, parent_grid_ratio = 1,3,
 i_parent_start = 1,{istart}, j_parent_start = 1,{jstart},
 e_we = 241,{ni}, e_sn = 151,{nj},
 geog_data_res = 'default','default',
 dx = 9000, dy = 9000,
 map_proj = 'lambert', ref_lat = 39.5, ref_lon = 35.0,
 truelat1 = 30.0, truelat2 = 60.0, stand_lon = 35.0,
 geog_data_path = '{geo}',
/
&ungrib
 out_format = 'WPS', prefix = 'FILE',
/
&metgrid
 fg_name = 'FILE', io_form_metgrid = 2,
/
""")
    # WPS output vertical levels depend on GFS product. Generate the WRF
    # namelist only after reading met_em attributes (requires netCDF4).
    if a.intermediate:
        for f in inputs:link(f,pre/f.name)
    else:
        run_cmd([pre/'link_grib.csh',*inputs],pre,'link.log')
    if a.prepare_only:
        print('WPS input prepared, no forecast generated:',pre);return
    for exe in (('geogrid','metgrid') if a.intermediate else ('geogrid','ungrib','metgrid')):
        run_cmd([pre/(exe+'.exe')],pre,exe+'.log')
    met=sorted(pre.glob('met_em.d0*.nc'))
    if len(met)!=2*(a.hours//3+1): raise RuntimeError('Incomplete WPS output')
    from netCDF4 import Dataset
    with Dataset(str(met[0])) as ds:
        levels=len(ds.dimensions['num_metgrid_levels'])
        soil=len(ds.dimensions['num_st_layers'])
        if a.intermediate and soil!=4:raise RuntimeError('ECMWF input must contain all four soil layers')
    for x in met:link(x,out/x.name)
    def pair(name, val): return f" {name} = {val},{val},"
    date_lines='\n'.join(pair(prefix+'_'+part, getattr(date,part)) for prefix,date in [('start',start),('end',end)] for part in ('year','month','day','hour'))
    (out/'namelist.input').write_text(f"""&time_control
 run_days = 0, run_hours = {a.checkpoint_at or a.hours}, run_minutes = 0, run_seconds = 0,
{date_lines}
 interval_seconds = 10800,
 input_from_file = .true.,.true.,
 history_interval = 60,60, frames_per_outfile = 1,1,
 restart = .false., restart_interval = {(a.checkpoint_at or 24)*60}, io_form_history = 2, io_form_restart = 2,
 io_form_input = 2, io_form_boundary = 2,
/
&domains
 time_step = 45, max_dom = 2,
 e_we = 241,{ni}, e_sn = 151,{nj}, e_vert = 45,45,
 p_top_requested = 5000, num_metgrid_levels = {levels},
 num_metgrid_soil_levels = {soil},
 dx = 9000,3000, dy = 9000,3000,
 grid_id = 1,2, parent_id = 0,1,
 i_parent_start = 1,{istart}, j_parent_start = 1,{jstart},
 parent_grid_ratio = 1,3, parent_time_step_ratio = 1,3,
 feedback = 1, smooth_option = 0,
/
&physics
 mp_physics = 8,8, ra_lw_physics = 4,4, ra_sw_physics = 4,4,
 radt = 15,15, sf_sfclay_physics = 1,1,
 sf_surface_physics = 2,2, bl_pbl_physics = 1,1,
 cu_physics = 1,0, cudt = 5,5,
 num_soil_layers = 4,
/
&dynamics
 w_damping = 1, diff_opt = 1,1, km_opt = 4,4,
 diff_6th_opt = 0,0, base_temp = 290.,
 damp_opt = 3, zdamp = 5000.,5000., dampcoef = 0.2,0.2,
 khdif = 0,0, kvdif = 0,0,
 non_hydrostatic = .true.,.true.,
 moist_adv_opt = 1,1, scalar_adv_opt = 1,1,
/
&bdy_control
 spec_bdy_width = 5, specified = .true.,.false.,
 nested = .false.,.true.,
/
&namelist_quilt
 nio_tasks_per_group = 0, nio_groups = 1,
/
""")
    prefix=['mpirun','-np',str(a.ranks)] if a.ranks>1 else []
    run_cmd(prefix+[out/'real.exe'],out,'real.log')
    if not all((out/x).is_file() for x in ('wrfinput_d01','wrfinput_d02','wrfbdy_d01')):raise RuntimeError('Incomplete initial/boundary conditions')
    stop=start+dt.timedelta(hours=a.checkpoint_at or a.hours)
    integrate(out,prefix,stop)
    if a.checkpoint_at:
        for d in (1,2):
            f=out/f'wrfrst_d0{d}_{dates(stop)}'
            if not f.is_file() or not f.stat().st_size: raise RuntimeError(f'Missing restart: {f.name}')

def integrate(out,prefix,end):
    dates=lambda d:d.strftime('%Y-%m-%d_%H:%M:%S')
    run_cmd(prefix+[out/'wrf.exe'],out,'wrf.log')
    if not all((out/f'wrfout_d0{d}_{dates(end)}').is_file() for d in (1,2)):raise RuntimeError('Forecast did not reach requested end')
    if not any('SUCCESS COMPLETE WRF' in x.read_text(errors='replace') for x in out.glob('rsl.out.0000')):raise RuntimeError('WRF completion marker missing')
    print('WRF completed:',out)
if __name__=='__main__': main()
