@echo off
echo starting venv
call venv\Scripts\activate
echo starting indexing
python command.py -p P:\noshare\pics\ -r -s -o XMP -f st
pause