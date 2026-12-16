@echo off
rem One-time course data for DB101 (run_local.bat must be running):
rem  1) download Role 5's ready-made Chroma from the team Drive   -> chroma_from_drive\
rem  2) download the 18 course files and add them to the course   -> course_materials\
rem  3) copy the ready-made embeddings into the app's search (no Gemini calls), restart the servers
cd /d "%~dp0"
call "%~dp0get_drive_chroma.bat"
call "%~dp0load_materials.bat"
call "%~dp0import_drive_chroma.bat"
echo Done. See drive-chroma-log.txt, materials-log.txt and import-log.txt
