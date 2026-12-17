#!/usr/bin/env python3
"""一键启动 VAULT 工作台（Windows / macOS / Linux 通用）。

复用已在运行的本机服务；否则挑选空闲端口在后台启动 server.py，并打开浏览器。
不依赖第三方包，仅使用 Python 3.9+ 标准库。
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
RUNTIME = BASE / 'tmp' / 'launcher'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PORTS = list(range(8766, 8776)) + [8765]
IS_WINDOWS = os.name == 'nt'


def is_vault(port):
    """确认端口上运行的是本项目的 VAULT 服务。"""
    try:
        with OPENER.open(f'http://127.0.0.1:{port}/api/status', timeout=1) as response:
            status = json.load(response)
        with OPENER.open(f'http://127.0.0.1:{port}/workbench.html', timeout=1) as response:
            page = response.read().decode('utf-8', 'ignore')
        return (status.get('local') is True
                and 'VAULT · 收纳工作台' in page)
    except (OSError, ValueError):
        return False


def available(port):
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def spawn_server(port, log_path):
    """后台常驻启动服务，关闭本启动器/命令行窗口后服务仍可访问。"""
    kwargs = dict(cwd=str(BASE), stdin=subprocess.DEVNULL,
                  stdout=log_path, stderr=subprocess.STDOUT, close_fds=True)
    if IS_WINDOWS:
        flags = getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0) | getattr(subprocess, 'DETACHED_PROCESS', 0)
        # 不弹出额外的黑色控制台窗口；DETACHED_PROCESS 与 CREATE_NO_WINDOW 不同时使用，避免冲突
        kwargs['creationflags'] = flags
    else:
        kwargs['start_new_session'] = True
    return subprocess.Popen([sys.executable, '-u', str(BASE / 'server.py'), '--port', str(port)], **kwargs)


def open_browser(url):
    try:
        if webbrowser.open(url):
            return True
    except Exception:
        pass
    if IS_WINDOWS:
        try:
            os.startfile(url)  # noqa: S606 - 打开本机地址
            return True
        except OSError:
            pass
    return False


def log_tail(path, lines=8):
    try:
        text = path.read_text(encoding='utf-8', errors='replace').strip().splitlines()
        return '\n'.join(text[-lines:])
    except OSError:
        return ''


def main():
    RUNTIME.mkdir(parents=True, exist_ok=True)
    log_path = RUNTIME / 'server.log'

    # 1. 复用已在运行的本项目服务
    port = next((p for p in PORTS if is_vault(p)), None)
    reused = port is not None

    # 2. 否则挑空闲端口后台启动
    if port is None:
        started = None
        last_error = None
        for candidate in PORTS:
            if not available(candidate):
                last_error = f'端口 {candidate} 已被占用'
                continue
            with log_path.open('ab') as log:
                process = spawn_server(candidate, log)
            ready = False
            for _ in range(60):
                if process.poll() is not None:
                    break
                if is_vault(candidate):
                    ready = True
                    break
                time.sleep(0.25)
            if ready:
                port = candidate
                started = process
                break
            if process.poll() is None:
                process.terminate()
            last_error = f'端口 {candidate} 启动失败'
        if port is None:
            print('VAULT 服务启动失败：' + (last_error or '没有可用端口'), file=sys.stderr)
            detail = log_tail(log_path)
            if detail:
                print('--- 最近日志 ---\n' + detail, file=sys.stderr)
            return 1
        print(f'VAULT 工作台已启动：http://127.0.0.1:{port}/workbench.html')
        print(f'服务在后台运行（日志：{log_path}），关闭本窗口不影响使用。')
    else:
        print(f'检测到工作台已在运行：http://127.0.0.1:{port}/workbench.html')

    try:
        with OPENER.open(f'http://127.0.0.1:{port}/api/status', timeout=2) as response:
            info = json.load(response)
        if info.get('ready'):
            total, avail = info.get('stlTotal', 0), info.get('stlAvailable', 0)
            note = '' if avail >= total else f'（旧版模型库兼容模式，缺少 {total - avail} 个文件，对应模块会给出缺件提示）'
            print(f"模型库压缩包：{info.get('archivePath', '')} · {avail}/{total} 个 STL 可用{note}")
            print(f"按需读取：只把当前需要的模型文件解压到本地缓存（tmp/library，使用 {info.get('extractor') or '系统解压工具'}）。")
        else:
            print('提示：' + (info.get('error') or '未找到模型库压缩包；二维界面可用，三维预览、STL 打包与 3MF 导出需补齐压缩包。'))
    except (OSError, ValueError):
        pass

    print('再次双击本程序即可直接打开，无需重复安装。')
    url = f'http://127.0.0.1:{port}/workbench.html'
    if not open_browser(url):
        print('未能自动打开浏览器，请手动访问上面的地址。')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # 兜底显示错误信息
        print(f'无法打开 VAULT 工作台：{error}', file=sys.stderr)
        sys.exit(1)
