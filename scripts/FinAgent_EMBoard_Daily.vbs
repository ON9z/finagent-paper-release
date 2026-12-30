Set sh=CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:/Users/<USER>\finagent"
WScript.Quit sh.Run("cmd /c ""C:/Users/<USER>\finagent\em_board_daily.bat""", 0, True)
