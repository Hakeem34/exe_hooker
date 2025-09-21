import os
import re
import sys
import time
import subprocess

myself_pid = 0


#/*****************************************************************************/
#/* ログ出力                                                                  */
#/*****************************************************************************/
def log_out(text):
   ts = time.strftime("[%Y/%m/%d %H:%M:%S]")
   print(f'{ts}:[{myself_pid}]:{text}')



#/*****************************************************************************/
#/* オリジナルのexeを実行                                                     */
#/*****************************************************************************/
def run_and_inherit_stdio(original_path, args):
    stdin  = sys.stdin.buffer  if hasattr(sys.stdin,  "buffer") else sys.stdin
    stdout = sys.stdout.buffer if hasattr(sys.stdout, "buffer") else sys.stdout
    stderr = sys.stderr.buffer if hasattr(sys.stderr, "buffer") else sys.stderr

    # 実行コマンド
    cmd = [original_path] + args

    log_out(f"Executing: {cmd}\n")

    # 注意: shell=False を推奨。Windows上のパスやスペースに注意。
    # Popen にファイルオブジェクトを渡すと内部で handle を複製して渡すため、
    # コンパイラの出力はそのままコンソールに現れます（大きなバッファでも流れる）。
    proc = subprocess.Popen(
        cmd,
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        cwd=os.getcwd(),
        env=os.environ,
        shell=False
    )

    return proc


#/*****************************************************************************/
#/* フック実行前処理                                                          */
#/*****************************************************************************/
def pre_execution(target, args):
    return


#/*****************************************************************************/
#/* フック実行後処理                                                          */
#/*****************************************************************************/
def post_execution(returncode):
    return


#/*****************************************************************************/
#/* メイン関数                                                                */
#/*****************************************************************************/
def main():
    global myself_pid

    myself      = sys.argv.pop(0)
    myself_abs  = os.path.abspath(myself)
    mydir_abs   = os.path.dirname(myself_abs)
    current_dir = os.getcwd()
    args        = []

    myself_pid  = os.getpid()
    myself_name = os.path.splitext(os.path.basename(myself_abs))[0]
    myself_ext  = os.path.splitext(os.path.basename(myself_abs))[1]
    if (myself_ext == ''):
        myself_ext = '.exe'

    original_exe = mydir_abs + '\\' + myself_name + '_org' + myself_ext
    log_out(f'Hooking {myself_name}{myself_ext} -> {original_exe} @ {current_dir}')

    argc = 0
    while(len(sys.argv)):
        arg = sys.argv.pop(0)
        argc += 1
        log_out(f'arg[{argc:02}] : {arg}')
        args.append(arg)

    if (os.path.isfile(original_exe)):
        pre_execution(myself, args)
        proc = run_and_inherit_stdio(original_exe, args)
        # 子プロセスが終わるのを待つ（Ctrl+C はここで KeyboardInterrupt を発生させる）
        try:
            returncode = proc.wait()
        except KeyboardInterrupt:
            # Ctrl+C が来たら子プロセスに CTRL+C を送るのが面倒なので、まずプロセスを terminate
            log_out("KeyboardInterrupt: terminating child\n")
            try:
                proc.terminate()
            except Exception:
                pass
            returncode = proc.wait()

        post_execution(returncode)
        log_out(f"Child exited with code {returncode}\n")
    else:
        log_out(f'original file is missing!')

    return



if __name__ == "__main__":
    main()


