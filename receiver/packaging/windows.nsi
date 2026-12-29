Unicode True
Name "TouchMic Receiver"
OutFile "${OUTPUT}"
Icon "assets/touchmic.ico"
UninstallIcon "assets/touchmic.ico"
InstallDir "$LOCALAPPDATA\Programs\TouchMic"
RequestExecutionLevel user
SetCompressor /SOLID lzma
AutoCloseWindow true
ShowInstDetails nevershow
VIProductVersion "1.4.0.0"
VIAddVersionKey "ProductName" "TouchMic Receiver"
VIAddVersionKey "FileDescription" "TouchMic Receiver Setup"
VIAddVersionKey "FileVersion" "1.4.0"
VIAddVersionKey "LegalCopyright" "GPL-3.0"
LoadLanguageFile "${NSISDIR}\\Contrib\\Language files\\English.nlf"
LoadLanguageFile "${NSISDIR}\\Contrib\\Language files\\SimpChinese.nlf"
LoadLanguageFile "${NSISDIR}\\Contrib\\Language files\\Japanese.nlf"
LangString NeedX64 ${LANG_ENGLISH} "TouchMic requires 64-bit Windows."
LangString NeedX64 ${LANG_SIMPCHINESE} "TouchMic 需要 64 位 Windows。"
LangString NeedX64 ${LANG_JAPANESE} "TouchMic には 64 ビット版の Windows が必要です。"
LangString CloseApp ${LANG_ENGLISH} "Please close TouchMic before updating."
LangString CloseApp ${LANG_SIMPCHINESE} "请先退出 TouchMic 再更新。"
LangString CloseApp ${LANG_JAPANESE} "更新前に TouchMic を終了してください。"
LangString un.CloseApp ${LANG_ENGLISH} "Please close TouchMic first."
LangString un.CloseApp ${LANG_SIMPCHINESE} "请先退出 TouchMic。"
LangString un.CloseApp ${LANG_JAPANESE} "先に TouchMic を終了してください。"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
!include "x64.nsh"
!include "LogicLib.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\TouchMic"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "$(NeedX64)"
    Abort
  ${EndIf}
  FindWindow $0 "TouchMicDesktop"
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "$(CloseApp)"
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR\runtime"
  File /r "${PAYLOAD}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortCut "$DESKTOP\TouchMic.lnk" "$INSTDIR\runtime\pythonw.exe" ' "$INSTDIR\runtime\windows_gui.py"' "$INSTDIR\runtime\touchmic.ico"
  CreateShortCut "$SMPROGRAMS\TouchMic.lnk" "$INSTDIR\runtime\pythonw.exe" ' "$INSTDIR\runtime\windows_gui.py"' "$INSTDIR\runtime\touchmic.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "TouchMic Receiver"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "1.4.0"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\runtime\touchmic.ico"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  Exec '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\runtime\windows_gui.py"'
SectionEnd

Section "Uninstall"
  FindWindow $0 "TouchMicDesktop"
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "$(un.CloseApp)"
    Abort
  ${EndIf}
  Delete "$DESKTOP\TouchMic.lnk"
  Delete "$SMPROGRAMS\TouchMic.lnk"
  DeleteRegKey HKCU "${KEY}"
  RMDir /r "$INSTDIR\runtime"
  Delete "$INSTDIR\port.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
