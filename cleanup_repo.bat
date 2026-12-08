@echo off
rem T.O.DAY - one-time cleanup of the repository (run once by double-click, then delete this file)
rem Every line removes or renames only the files listed here.
cd /d "%~dp0"

echo 1. Old copy of report.py at the root (the current one is src\report.py)
if exist report.py del /q report.py

echo 2. narrow_south: run 21 of the final run belongs to data\narrow_south\results
rem     (the file there is from the previous run, 216 solid elements)
if exist results\narrow_south\design_run21.csv move /y results\narrow_south\design_run21.csv data\narrow_south\results\design_run21.csv

echo 3. narrow_south: archive files left from the previous run
rem     final run: run 4 has 49 iterations, run 13 has 61; the previous run had 71
for /L %%k in (50,1,71) do (
  for %%m in (design UDI UDI_low UDI_up) do if exist data\narrow_south\results\archive\%%m_r4_k%%k.csv del /q data\narrow_south\results\archive\%%m_r4_k%%k.csv
)
for /L %%k in (62,1,71) do (
  for %%m in (design UDI UDI_low UDI_up) do if exist data\narrow_south\results\archive\%%m_r13_k%%k.csv del /q data\narrow_south\results\archive\%%m_r13_k%%k.csv
)
if exist data\narrow_south\results\archive\facade.csv.csv del /q data\narrow_south\results\archive\facade.csv.csv

echo 4. Same file names in every case: final_design.csv, final_evaluation.csv
call :rename results\narrow_south final_design_ns.csv final_design.csv
call :rename results\narrow_south final_evaluation_ns.csv final_evaluation.csv
call :rename results\wide_south final_design_ws.csv final_design.csv
call :rename results\wide_south final_evaluation_ws.csv final_evaluation.csv
call :rename results\wide_east final_evaluation_we.csv final_evaluation.csv

echo 5. Pre-calculation folders: keep only average{e}_.csv and sensors.csv
for %%c in (narrow_east narrow_south wide_east wide_south) do (
  if exist data\%%c\precalc\*.png del /q data\%%c\precalc\*.png
  if exist data\%%c\precalc\UDI*.csv del /q data\%%c\precalc\UDI*.csv
  if exist data\%%c\precalc\*.zip del /q data\%%c\precalc\*.zip
  if exist data\%%c\precalc\data.csv del /q data\%%c\precalc\data.csv
)

echo 6. Colibri file in the random layouts of wide_east
if exist data\wide_east\random\data.csv del /q data\wide_east\random\data.csv

echo.
echo Done. You can delete cleanup_repo.bat now.
pause
goto :eof

:rename
rem  %1 folder, %2 old name, %3 new name: if the new name already exists, the old file is deleted
if not exist %1\%2 goto :eof
if exist %1\%3 (
  del /q %1\%2
) else (
  ren %1\%2 %3
)
goto :eof
