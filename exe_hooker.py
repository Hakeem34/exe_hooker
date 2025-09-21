import os
import re
import sys
import time
import shutil
import errno
import subprocess
from pathlib import Path
from win32com.shell import shell, shellcon  # pycharm cannot find those import but it will be interpreted

from PIL import Image
import win32api
import win32con
import win32gui
import win32ui


g_back_up     = 0
g_uninstall   = 0
g_restore     = 0
g_back_dir    = ''
g_script_path = ''
g_target_exes = []
g_backup_exes = []


SHGFI_ICON = 0x000000100
SHGFI_ICONLOCATION = 0x000001000
SHGFI_USEFILEATTRIBUTES = 0x000000010
#SHIL_SIZE = 0x00001
SHIL_SIZE = 0x00002


RE_HOOK_EXE = re.compile(r'(.+)_org.exe$')


#/*****************************************************************************/
#/* ICON画像データの取得と保存                                                */
#/*****************************************************************************/
def save_icon(target_file, target_icon):
    ret, info = shell.SHGetFileInfo(target_file, 0, SHGFI_ICONLOCATION | SHGFI_ICON | SHIL_SIZE | SHGFI_USEFILEATTRIBUTES)
    hIcon, iIcon, dwAttr, name, typeName = info
    ico_x = win32api.GetSystemMetrics(win32con.SM_CXICON)
    hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
    hbmp = win32ui.CreateBitmap()
    hbmp.CreateCompatibleBitmap(hdc, ico_x, ico_x)
    hdc = hdc.CreateCompatibleDC()
    hdc.SelectObject(hbmp)
    hdc.DrawIcon((0, 0), hIcon)
    win32gui.DestroyIcon(hIcon)

    bmpinfo = hbmp.GetInfo()
    bmpstr = hbmp.GetBitmapBits(True)

    img = Image.frombuffer(
        "RGBA",
        (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
        bmpstr, "raw", "BGRA", 0, 1
    )

    img.save(target_icon, format="ICO", sizes=[(32, 32)])
    return img



#/*****************************************************************************/
#/* 実行ファイルの作成                                                        */
#/*****************************************************************************/
def make_executable(exe_file):
    exe_name = os.path.splitext(os.path.basename(exe_file))[0]

    tmp_path = 'hook_tmp'
    os.makedirs(tmp_path, exist_ok = True)
    os.chdir(tmp_path)

    target_script = exe_name + '.py'
    target_icon   = exe_name + '.ico'

    if (target_script == 'exe_hook.py'):
        print(f'このファイル{exe_file}はhook対象にてきません')
        exit(-1)

    shutil.copy2(g_script_path + '\\exe_hook.py', target_script)
    img = save_icon(exe_file, target_icon)

    cmd_text = f'pyinstaller "{target_script}" --onefile --console --clean --icon="{target_icon}"'
    returncode = subprocess.run(cmd_text, shell=True, capture_output=True, text=True)
    os.chdir('..')

    ret_path = os.path.abspath(tmp_path + '\\dist\\' + os.path.basename(exe_file))
    print(f'EXE生成が完了しました。 : {ret_path}')

    #/* 生成したEXEファイルの絶対パスを返す */
    return ret_path



#/*****************************************************************************/
#/* Hookファイルの作成とインストール                                          */
#/*****************************************************************************/
def install_hook(target_path, hook_exe):
    target_dir  = os.path.dirname(os.path.abspath(target_path))
    target_name = os.path.splitext(os.path.basename(target_path))[0]
    target_ext  = os.path.splitext(os.path.basename(target_path))[1]

    original_copy = target_dir + '\\' + target_name + '_org' + target_ext
    if (os.path.isfile(original_copy)):
        print(f'{original_copy} is already exists!')
        return

    if (result := RE_HOOK_EXE.match(target_path)):
        hook_exist = result.group(1) + target_ext
        if (os.path.isfile(hook_exist)):
            print(f'{target_path} is hooked exe file! ({hook_exist})')
            return

    print(f'ファイル {target_path} のフックを作成します')
    if (g_back_up):
        shutil.copy2(target_path, g_back_dir)

    if (hook_exe == ''):
        hook_exe = make_executable(target_path)

    shutil.move(target_path, original_copy)
    shutil.copy2(hook_exe, target_path)
    return


#/*****************************************************************************/
#/* Hookファイルのアンインストール                                            */
#/*****************************************************************************/
def uninstall_hook(target_path):
    target_dir  = os.path.dirname(os.path.abspath(target_path))
    target_name = os.path.splitext(os.path.basename(target_path))[0]
    target_ext  = os.path.splitext(os.path.basename(target_path))[1]

    original_copy = target_dir + '\\' + target_name + '_org' + target_ext
    if (os.path.isfile(original_copy)):
        pass
    else:
        print(f'{original_copy} is not found!')
        return

    print(f'ファイル {target_path} のフックをアンインストールします')
    os.remove(target_path)
    shutil.move(original_copy, target_path)
    return


#/*****************************************************************************/
#/* Hook対象ファイルの復旧                                                    */
#/*****************************************************************************/
def restore_hook(target_path):
    target_dir  = os.path.dirname(os.path.abspath(target_path))
    target_name = os.path.splitext(os.path.basename(target_path))[0]
    target_ext  = os.path.splitext(os.path.basename(target_path))[1]

    original_copy = target_dir + '\\' + target_name + '_org' + target_ext
    back_up_copy = g_back_dir + '\\' + os.path.basename(target_path)
    if (os.path.isfile(back_up_copy)):
        print(f'ファイル {target_path} のフックを復旧します')

        #/* 指定のexeファイルが存在しなくても、バックアップフォルダに存在していれば、復旧する */
        if (os.path.isfile(target_path)):
            os.remove(target_path)
        if (os.path.isfile(original_copy)):
            os.remove(original_copy)

        shutil.copy2(back_up_copy, target_path)
    else:
        print(f'ファイル {target_name + target_ext} のバックアップが見つかりません')

    return


#/*****************************************************************************/
#/* ファイル指定の場合の処理                                                  */
#/*****************************************************************************/
def handle_single_file(target_path):
    #/* exeファイル指定の場合 */
    if (g_restore):
        restore_hook(target_path)
    elif (g_uninstall):
        uninstall_hook(target_path)
    else:
        install_hook(target_path, '')
    return


#/*****************************************************************************/
#/* 存在しないファイル指定の場合の処理                                        */
#/*****************************************************************************/
def handle_missing_file(target_path):
    if (g_restore):
        if (g_back_dir + '\\' + os.path.basename(target_path) in g_backup_exes):
            restore_hook(target_path)
        else:
            print(f'{os.path.basename(target_path)} is not in backups')
    else:
        print(f'{target_path} は有効なファイル／フォルダではありません')
    return


#/*****************************************************************************/
#/* フォルダ指定の場合の処理                                                  */
#/*****************************************************************************/
def handle_directory(target_path):
    hook_exe = ''
    if (target_path[-1] != '\\'):
        target_path += '\\'

    list = os.listdir(target_path)
    for file in list:
        ext  = os.path.splitext(os.path.basename(file))[1]
        if (os.path.isfile(target_path + file)) and (ext == '.exe'):
            if (g_restore):
                restore_hook(target_path + file)
            elif (g_uninstall):
                uninstall_hook(target_path + file)
            else:
                #/* フォルダ指定の場合は最初のExeのフックExeを使いまわす */
                if (hook_exe == ''):
                    hook_exe = make_executable(target_path + file)

                install_hook(target_path + file, hook_exe)

    for back_exe in g_backup_exes:
        target_exe = target_path + os.path.basename(back_exe)
        if target_exe in g_target_exes:
#           print(f'{target_exe} is in {target_path}')
            pass
        elif (g_restore):
            restore_hook(target_exe)


    return


#/*****************************************************************************/
#/* メイン関数                                                                */
#/*****************************************************************************/
def main():
    global g_back_up
    global g_back_dir
    global g_uninstall
    global g_restore
    global g_script_path
    global g_target_exes
    global g_backup_exes

    target_path = ''

    arg_0 = sys.argv.pop(0)
    g_script_path = os.path.dirname(os.path.abspath(arg_0))

    #/* コマンドライン引数処理 */
    while(len(sys.argv)):
        arg = sys.argv.pop(0)
        if (arg == '-U') or (arg == '--unistall'):
            if (g_back_up) or (g_restore):
                print(f'複数オプション(-R/-U/-B)は指定できません')
                exit(-1)

            g_uninstall = 1
        elif (arg == '-B') or (arg == '--backup'):
            if (g_uninstall) or (g_restore):
                print(f'複数オプション(-R/-U/-B)は指定できません')
                exit(-1)

            g_back_up = 1
            g_back_dir = 'hook_bup_' + time.strftime("%Y%m%d_%H%M%S")
            print(f'{g_back_dir}にHook対象のバックアップを保存します')
        elif (arg == '-R') or (arg == '--restore'):
            if (g_uninstall) or (g_back_up):
                print(f'複数オプション(-R/-U/-B)は指定できません')
                exit(-1)

            g_restore = 1
            if (len(sys.argv)):
                arg = sys.argv.pop(0)
                if os.path.isdir(arg):
                    g_back_dir = arg
                else:
                    print(f'バックアップフォルダを指定してください')
                    exit(-1)
            else:
                print(f'バックアップフォルダを指定してください')
                exit(-1)
        else:
            if (target_path == ''):
                target_path = arg
            else:
                print(f'ファイル／フォルダは一つだけ指定してください')
                exit(-1)

    if (target_path == ''):
        print(f'ファイル／フォルダを一つだけ指定してください')
        exit(-1)


    #/* exeファイルの検索、リストアップ */
    if os.path.isdir(target_path):
        #/* フォルダ指定の場合、exeファイルのリストを作成する */
        list = os.listdir(target_path)
        for file in list:
            ext  = os.path.splitext(os.path.basename(file))[1]
            if (os.path.isfile(target_path + file)) and (ext == '.exe'):
                g_target_exes.append(target_path + file)
    elif not os.path.isfile(target_path):
        if not g_restore:
            print(f'{target_path}は存在しません')
            exit(-1)

    #/* バックアップディレクトリの作成 */
    if (g_back_up):
        os.makedirs(g_back_dir, exist_ok = True)

    #/* バックアップディレクトリのexeリスト作成 */
    if (g_restore):
        list = os.listdir(g_back_dir)
        for file in list:
#           print(f'backup : {file}')
            ext  = os.path.splitext(os.path.basename(file))[1]
            if (os.path.isfile(g_back_dir + '\\' + file)) and (ext == '.exe'):
                g_backup_exes.append(g_back_dir + '\\' + file)

    #/* オプションごとの処理 */
    target_ext  = os.path.splitext(os.path.basename(target_path))[1]
    if (os.path.isfile(target_path)) and (target_ext == '.exe'):
        #/* exeファイル指定の場合 */
        handle_single_file(target_path)
    elif  (os.path.isdir(target_path)):
        #/* フォルダ指定の場合 */
        handle_directory(target_path)
    else:
        #/* 存在しないファイルの場合 */
        handle_missing_file(target_path)

    return


if __name__ == "__main__":
    main()


