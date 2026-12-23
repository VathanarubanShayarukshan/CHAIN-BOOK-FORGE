' Chain Book Forge - hidden background launcher.
' Runs run_bg.bat with a hidden console window (0 = hidden, False = don't wait).
Dim fso, shell, here, bat
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
bat = fso.BuildPath(here, "run_bg.bat")
shell.CurrentDirectory = here
shell.Run Chr(34) & bat & Chr(34), 0, False
