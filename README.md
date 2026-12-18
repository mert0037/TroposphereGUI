# ART Troposphere Lab

Local browser interface for the [Ankara Ray-tracing Tools (ART)](https://github.com/ART-Ankara-Ray-tracing-Tools/Software) MATLAB solver. A graduation-project prototype for loading station/atmospheric inputs and visualizing tropospheric delays.

## Windows quick start

1. Install **Python 3.10 or newer** (enable the Python launcher or add Python to PATH).
2. Download this repository using **Code > Download ZIP** and extract it. Rename the extracted directory to `TroposphereGUI` if desired.
3. Double-click `setup.cmd` once. It creates a local `.venv` and installs the packages in `requirements.txt`. Internet access is needed for this step.
4. Double-click `start_app.cmd`. Open http://127.0.0.1:8765 if the browser does not open automatically.
5. Select **Open verified regional case**, then **Output & Plots**. Choose ARTU, SWD, 3 degrees and all azimuths, then open the plot window. ZWD provides a four-epoch zenith plot.
6. Use `stop_app.cmd` to stop the local service when finished.

**Viewing the included 16 saved results does not require MATLAB or an ART installation.** Python is still required: opening `index.html` directly does not start the application. The application is local-only, not a GitHub Pages site.

## Running a new calculation

Install MATLAB (verified with R2023a on Windows). Download the upstream ART repository, extract it and name its directory `ART`. Keep the two directories alongside each other:

```text
Project/
  ART/
    CODE/
    INPUT/
    UNDULATIONS/
    run.m
    run_parallel.m
  TroposphereGUI/
    app/
    src/
    start_app.cmd
```

The default executable is `C:\Program Files\MATLAB\R2023a\bin\matlab.exe`. For another installation, launch from PowerShell in the application directory with the correct path:

```powershell
$env:ART_MATLAB = 'C:\Program Files\MATLAB\R2024b\bin\matlab.exe'
.\start_app.cmd
```

Load the verified regional case, select **Serial**, set elevations to `3,10` and azimuths to `0,90`, then run the calculation to reproduce the small validation case. Parallel mode additionally requires Parallel Computing Toolbox and an available license. The full global example can require substantially more RAM than the small regional case.

## How it works

Browser (HTML/CSS/JavaScript) -> local Python HTTP server -> isolated job directory and JSON settings -> `matlab -batch art_web_run` -> original ART solver -> `.art` files -> Python parsing -> browser plots.

`src/matlab/art_web_run.m` is our adapter. The adapter applies the working-copy adjustments described below. Each job gets its own inputs, solver copies, settings, log and outputs under `runtime/jobs/`. Uploaded station files remain unchanged; edited stations are saved as a managed working copy that can be downloaded.

## Source layout

- `app/web/`: interface, offline map and separate plot pages; CSV/SVG exports.
- `app/server.py`: file handling, job orchestration and output parsing.
- `app/launch.py`: local launcher.
- `src/matlab/`: MATLAB adapter.
- `data/verification/`: regional input and ARTU station used for validation.
- `results/regional_verification/`: four saved epochs, 16 result records.
- `docs/`: implementation status and learning notes.
- `learning/`: earlier MATLAB exercises, not required to run the web interface.

## Validation and limitations

Verified: real serial calculation for ARTU, two elevations (3/10 degrees), two azimuths (0/90 degrees), four epochs, totaling 16 records. The six delay components at 3 degrees/0 degrees agree with the upstream sample at its printed precision for all four epochs. HTTP-to-MATLAB workflow, result parsing, SWD/ZWD plots and CSV export were exercised.

Completed on 18 December 2026: select **Open 960 saved records** to view 5 stations x 8 azimuths x 6 elevations x 4 epochs. All six delay components match the 20 upstream and 16 regional reference rows at printed precision. This checks reproducibility, not independent accuracy.

For a new calculation select **Load ART inputs & 20 sample records**, optionally enter coordinates and choose **Use only this station**, set angles and run in serial mode. The bundled global 1-degree MAT is processed station by station with a shared global upper-atmosphere join height. Working copies enforce ray coverage and start above exact station grid heights. The original ART directory is preserved. This mode rejects regions crossing 0/360 degrees and latitudes at or beyond 75 degrees. Direct ECMWF download is not included.

Pending: four-worker parallel validation; broader NetCDF schema coverage. The regional crop is a bounded validation dataset, not a general solution for arbitrary station/ray coverage. NetCDF support expects the legacy ART variable schema; arbitrary modern ECMWF files are not silently converted.

Station uploads use classic MAT format (save with MATLAB `-v7`). Local state/uploads/logs and Python environments are excluded from Git. No user accounts, internet deployment or remote access are provided. Stop the server before updating its code.

## Attribution

ART solver and sample-derived verification data: ART-Ankara-Ray-tracing-Tools/Software, MIT license. See `THIRD_PARTY_NOTICES.txt`. The ART solver itself is downloaded separately. Natural Earth land boundaries are public domain. This interface is a student prototype, not an official ART release.

## NetCDF regression check (18 December 2026)

Select Load ART inputs & 20 sample records, clear the atmosphere, upload ART/INPUT/NETCDF/AN20250801UT00STP006GRD1000RNG024.nc and run in serial mode with the default five stations, eight azimuths and six elevations. Run the project Python interpreter with tests/verify_netcdf_job.py JOB_ID to create comparison.csv and validation.json in the job directory.

All 960 direction/time keys and all six printed delays plus three model parameters matched the MAT run. The ARTU 3-degree SWD export matched 32 records. This checks conversion and reproducibility for this single legacy global 1-degree file.
