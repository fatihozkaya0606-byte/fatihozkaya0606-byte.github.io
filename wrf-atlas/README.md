# Hava Atlas Pro — WRF-ARW pilot
Independent of the existing Android model pipeline. This does not install a WRF engine on Android or provide live WRF output by itself.

## Prerequisites
- Linux (e.g. Ubuntu/WSL2 on a PC), compiled WRF-ARW and WPS with compatible NetCDF/GRIB2 libraries, MPI for parallel execution, and WPS_GEOG static geography.
- Python 3, netCDF4, numpy, csh; sufficient CPU, RAM and disk. Pilot settings: 24 h, 9 km parent and 3 km nest, 45 vertical levels; these are initial experimental settings, not verified operational performance.
- Complete NOAA GFS 0.25 degree GRIB2 files for a single UTC run from lead 000 through 024 every 3 h (through 048 for 48 h). Use all required 3D, surface and soil fields. Do not substitute a map image or incomplete precipitation-only download.
- Official instructions: https://www2.mmm.ucar.edu/wrf/site/documentation/users_guide/compiling.html and https://www2.mmm.ucar.edu/wrf/site/input_data.html

## First run (example paths; adapt to your installed engine)
```sh
python3 wrf-atlas/run_wrf.py --wps /opt/WPS --wrf /opt/WRF --geog /data/WPS_GEOG --grib /data/gfs/20261205/06 --run 2026120506 --hours 24 --ranks 2 --work /data/atlas-case-2026120506
python3 wrf-atlas/export_wrf.py /data/atlas-case-2026120506/run /data/atlas-publish-2026120506 --run 2026120506
```
Use a new work/output directory each time. The runner rejects missing prerequisites and incomplete WRF output. The export writes the manifest only after both domains have complete hourly output. Host the exported directory over HTTPS with CORS allowing the Atlas app origin; in the Android WRF menu, enter the URL ending in /manifest.json. This is not an authenticated or signed data format; use a server you trust. The pilot viewer is separate from all existing GFS/ECMWF/ICON controls.

SNOWNC is snow water equivalent in mm, not snow depth. SNOWH is depth in m, converted to cm. Cloud maximum is the maximum layer fraction, not total cloud cover. No ECMWF-driven WRF or 1 km nest is configured yet. Compilation, runtime and forecast quality must be tested on a real Linux installation before operation; no live WRF data is bundled.
