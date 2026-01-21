@echo off
echo starting venv
call .venv\Scripts\activate
echo starting indexing
python command.py -p G:\nxt_willie\Kamera-Uploads\2006\ -r -s -o XMP -f wd
pause