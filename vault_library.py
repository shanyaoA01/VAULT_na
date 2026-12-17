# -*- coding: utf-8 -*-
"""模型库压缩包按需读取层。

不再依赖预先解压的模型文件夹：直接识别“0974-VAULT模块化收纳系统”压缩包（.rar/.zip/.7z），
只读取压缩包清单建立索引；当某个功能确实需要某个模型文件时，才把该文件解压到
项目内的 tmp/library 缓存目录。压缩包缺失、损坏或解压工具不可用时给出明确的中文错误。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
CACHE = BASE / 'tmp' / 'library'
STAGING = BASE / 'tmp' / 'library-extract'
ARCHIVE_STEM = '0974-VAULT模块化收纳系统'
ARCHIVE_EXTS = ('.rar', '.zip', '.7z')

IS_WINDOWS = os.name == 'nt'


class LibraryUnavailable(ValueError):
    """压缩包缺失、损坏或解压工具不可用：属于环境问题，而不是单个文件缺失。"""


class ExtractorError(RuntimeError):
    """解压工具执行失败。"""


def _run(cmd, timeout):
    """静默运行解压工具（Windows 下不弹出控制台窗口）。"""
    kwargs = dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    if IS_WINDOWS:
        kwargs['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    return subprocess.run(cmd, **kwargs)


def _decode(raw):
    for encoding in ('utf-8', 'gbk', 'mbcs'):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode('utf-8', 'replace')


def _clean_name(name):
    """把压缩包内路径规范为 POSIX 相对路径；不安全的路径返回 None。"""
    parts = [p for p in name.replace('\\', '/').split('/') if p not in ('', '.')]
    if not parts or any(p == '..' or ':' in p for p in parts):
        return None
    return '/'.join(parts)


class Extractor:
    name = '解压工具'

    def __init__(self, exe):
        self.exe = str(exe)

    def list(self, archive):  # -> dict[member_raw, size|None]
        raise NotImplementedError

    def extract(self, archive, members, dest):
        raise NotImplementedError


class Bandizip(Extractor):
    name = 'Bandizip'
    LINE = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s+(\S{4})\s+(\d+)\s+(\d+)\s+(.+?)\s*$')

    def list(self, archive):
        try:
            result = _run([self.exe, 'l', str(archive)], 180)
        except subprocess.TimeoutExpired:
            raise ExtractorError('读取压缩包清单超时')
        if result.returncode != 0:
            raise ExtractorError(f'读取压缩包清单失败（退出码 {result.returncode}）')
        entries = {}
        for line in _decode(result.stdout).splitlines():
            match = self.LINE.match(line)
            if not match or match.group(2).startswith('D'):
                continue
            entries[match.group(5)] = int(match.group(3))
        return entries

    def extract(self, archive, members, dest):
        # 注意：Bandizip 要求开关放在压缩包路径之前
        cmd = [self.exe, 'x', '-aoa', '-y', '-o:' + str(dest), str(archive), *members]
        try:
            result = _run(cmd, 900)
        except subprocess.TimeoutExpired:
            raise ExtractorError('解压超时')
        if result.returncode != 0:
            tail = _decode(result.stdout).strip().splitlines()[-1:] or ['']
            raise ExtractorError(f'解压工具返回退出码 {result.returncode}：{tail[0][:200]}')


class SevenZip(Extractor):
    name = '7-Zip'

    def list(self, archive):
        try:
            result = _run([self.exe, 'l', '-slt', str(archive)], 180)
        except subprocess.TimeoutExpired:
            raise ExtractorError('读取压缩包清单超时')
        if result.returncode != 0:
            raise ExtractorError(f'读取压缩包清单失败（退出码 {result.returncode}）')
        entries = {}
        for block in re.split(r'\r?\n\s*\r?\n', _decode(result.stdout)):
            info = {}
            for line in block.splitlines():
                if ' = ' in line:
                    key, value = line.split(' = ', 1)
                    info[key.strip()] = value.strip()
            path = info.get('Path')
            size = info.get('Size')
            if not path or size is None or not size.isdigit():
                continue
            attributes = info.get('Attributes', '')
            if attributes[:1] == 'D' or attributes.startswith('D_'):
                continue
            entries[path] = int(size)
        return entries

    def extract(self, archive, members, dest):
        cmd = [self.exe, 'x', '-y', '-o' + str(dest), str(archive), *members]
        try:
            result = _run(cmd, 900)
        except subprocess.TimeoutExpired:
            raise ExtractorError('解压超时')
        if result.returncode != 0:
            raise ExtractorError(f'解压工具返回退出码 {result.returncode}')


class UnRar(Extractor):
    name = 'WinRAR/UnRAR'

    def list(self, archive):
        try:
            result = _run([self.exe, 'lb', '-p-', str(archive)], 180)
        except subprocess.TimeoutExpired:
            raise ExtractorError('读取压缩包清单超时')
        if result.returncode != 0:
            raise ExtractorError(f'读取压缩包清单失败（退出码 {result.returncode}）')
        entries = {}
        for line in _decode(result.stdout).splitlines():
            line = line.strip()
            if not line or line.endswith('/') or line.endswith('\\'):
                continue
            entries[line] = None
        return entries

    def extract(self, archive, members, dest):
        cmd = [self.exe, 'x', '-y', '-o+', '-p-', str(archive), *members, str(dest) + os.sep]
        try:
            result = _run(cmd, 900)
        except subprocess.TimeoutExpired:
            raise ExtractorError('解压超时')
        if result.returncode != 0:
            raise ExtractorError(f'解压工具返回退出码 {result.returncode}')


def _extractor_kind(path):
    stem = Path(path).stem.lower()
    if stem in ('bz', 'bandizip'):
        return 'bandizip'
    if stem in ('7z', '7za', '7zz', '7zr'):
        return '7z'
    if stem.startswith('unrar'):
        return 'unrar'
    if stem in ('rar', 'winrar'):
        return 'winrar'
    return None


def _make_extractor(kind, exe):
    return {'bandizip': Bandizip, '7z': SevenZip, 'unrar': UnRar, 'winrar': UnRar}[kind](exe)


def find_extractor():
    """按 环境变量 → Bandizip → 7-Zip → WinRAR 的顺序查找可用解压工具。"""
    override = os.environ.get('VAULT_EXTRACTOR')
    if override:
        path = Path(override.strip().strip('"')).expanduser()
        kind = _extractor_kind(path)
        if path.is_file() and kind:
            return _make_extractor(kind, path)
        found = shutil.which(override.strip())
        if found and _extractor_kind(found):
            return _make_extractor(_extractor_kind(found), found)
        return None
    candidates = [
        ('bandizip', [shutil.which('bz'), shutil.which('bz.exe'),
                      r'C:\Program Files\Bandizip\bz.exe', r'C:\Program Files (x86)\Bandizip\bz.exe',
                      os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Bandizip', 'bz.exe')]),
        ('7z', [shutil.which('7z'), shutil.which('7za'), shutil.which('7zz'),
                r'C:\Program Files\7-Zip\7z.exe', r'C:\Program Files (x86)\7-Zip\7z.exe']),
        ('unrar', [shutil.which('unrar'),
                   r'C:\Program Files\WinRAR\UnRAR.exe', r'C:\Program Files (x86)\WinRAR\UnRAR.exe']),
        ('winrar', [shutil.which('rar'), shutil.which('winrar'),
                    r'C:\Program Files\WinRAR\WinRAR.exe', r'C:\Program Files (x86)\WinRAR\WinRAR.exe']),
    ]
    for kind, paths in candidates:
        for path in paths:
            if path and Path(path).is_file():
                return _make_extractor(kind, path)
    return None


_LIBRARY_DIR = re.compile(r'^\d{6}_VAULT_USSA(_S)?$')


def _map_entries(entries):
    """把压缩包成员映射为 模型库相对路径 -> (实际相对路径, 大小, 原始成员名, POSIX 成员路径)。"""
    index = {}
    names = set()
    for raw, size in entries.items():
        posix = _clean_name(raw)
        if not posix:
            continue
        parts = posix.split('/')
        root = next((i for i, part in enumerate(parts) if _LIBRARY_DIR.match(part)), None)
        if root is None:
            root = next((i - 1 for i, part in enumerate(parts) if part == '01. DRAWERS' and i > 0), None)
        if root is None:
            continue
        names.add(parts[root])
        rel = '/'.join(parts[root + 1:])
        if not rel:
            continue
        index.setdefault(rel.casefold(), (rel, size, raw, posix))
    return index, (sorted(names, key=lambda n: (n != '261021_VAULT_USSA_S', n))[-1] if names else 'VAULT_MODELS')


class Library:
    """压缩包模型库：发现压缩包、建立成员索引、按需解压到缓存目录。"""

    def __init__(self):
        self.lock = threading.RLock()
        self.archive = None
        self.extractor = None
        self.index = {}
        self.library_name = 'VAULT_MODELS'
        self.expected_archive = BASE.parent / (ARCHIVE_STEM + '.rar')
        self.ready = False
        self.error = None
        self.reason = None
        self._stamp = None
        self._last_probe = 0.0

    @property
    def cache_root(self):
        return CACHE

    # ---------- 发现与索引 ----------
    def _discover(self):
        env = os.environ.get('VAULT_ARCHIVE')
        if env:
            path = Path(env.strip().strip('"')).expanduser()
            self.expected_archive = path
            return path if path.is_file() else None
        self.expected_archive = BASE.parent / (ARCHIVE_STEM + '.rar')
        roots = [BASE.parent, BASE.parent.parent, BASE]
        for root in roots:
            for ext in ARCHIVE_EXTS:
                candidate = root / (ARCHIVE_STEM + ext)
                if candidate.is_file():
                    return candidate
        for root in (BASE.parent, BASE.parent.parent):
            for ext in ARCHIVE_EXTS:
                for candidate in sorted(root.glob('*0974-VAULT*' + ext)):
                    if candidate.is_file():
                        return candidate
        return None

    def _build(self):
        self.ready = False
        self.index = {}
        self.error = None
        self.reason = None
        archive = self._discover()
        self.archive = archive
        if archive is None:
            if os.environ.get('VAULT_ARCHIVE'):
                self.reason = 'missing'
                self.error = f'未找到模型库压缩包：{self.expected_archive}（环境变量 VAULT_ARCHIVE 指定的路径不存在）。请检查路径后刷新页面。'
            else:
                self.reason = 'missing'
                self.error = (f'未找到模型库压缩包“{ARCHIVE_STEM}.rar”：请把压缩包放到 {self.expected_archive}'
                              '（与项目文件夹同级），放入后刷新页面即可，无需重启服务。')
            return
        extractor = find_extractor()
        self.extractor = extractor
        if extractor is None:
            self.reason = 'no-extractor'
            self.error = ('未找到可用的解压工具：读取模型库压缩包需要本机安装 Bandizip、7-Zip 或 WinRAR 之一，'
                          '也可用环境变量 VAULT_EXTRACTOR 指定解压程序路径。')
            return
        try:
            entries = extractor.list(archive)
        except Exception as exc:  # ExtractorError / OSError 等
            self.reason = 'corrupt'
            self.error = (f'模型库压缩包无法读取或已损坏：{archive}（{exc}）。'
                          '请确认压缩包已完整下载且未被其他程序占用，再刷新页面重试。')
            return
        index, library_name = _map_entries(entries)
        if not index:
            self.reason = 'empty'
            self.error = (f'模型库压缩包中没有找到 VAULT 模型目录（应包含 261020_VAULT_USSA 或 261021_VAULT_USSA_S 文件夹）：{archive}。'
                          '请确认压缩包内容完整。')
            return
        stat = archive.stat()
        self.index = index
        self.library_name = library_name
        self._stamp = (stat.st_size, stat.st_mtime_ns)
        self.ready = True

    def _load(self, force=False):
        with self.lock:
            if self.ready and self.archive and self.archive.is_file():
                try:
                    stat = self.archive.stat()
                    if (stat.st_size, stat.st_mtime_ns) == self._stamp:
                        return
                except OSError:
                    pass
            now = time.time()
            if not force and self.error and now - self._last_probe < 1.5:
                return
            self._last_probe = now
            self._build()

    def require(self):
        self._load()
        if not self.ready:
            raise LibraryUnavailable(self.error or '模型库压缩包不可用')

    def resolve(self, rel):
        """不触发解压，返回 (实际相对路径, 每文件件数=1) 或 None。"""
        self._load()
        if not self.ready:
            return None
        item = self.index.get(rel.casefold())
        return (item[0], 1) if item else None

    def status(self):
        self._load()
        archive = self.archive
        return {
            'source': 'archive',
            'ready': self.ready,
            'libraryName': self.library_name if self.ready else None,
            'archivePath': str(archive) if archive else '',
            'expectedArchivePath': str(self.expected_archive),
            'libraryPath': str(archive) if archive else str(self.expected_archive),
            'cacheDir': str(CACHE),
            'extractor': self.extractor.name if self.extractor else None,
            'error': self.error,
            'reason': self.reason,
        }

    # ---------- 按需解压 ----------
    def _cached(self, actual, size):
        target = CACHE.joinpath(*actual.split('/'))
        try:
            if target.is_file() and (size is None or target.stat().st_size == size):
                return target
        except OSError:
            pass
        return None

    def materialize_many(self, rels):
        """确保给定的模型库相对路径都已解压到缓存；返回 {相对路径: 本地缓存路径}。"""
        self.require()
        result = {}
        pending = []
        for rel in rels:
            item = self.index.get(rel.casefold())
            if not item:
                raise FileNotFoundError(rel)
            actual, size, raw, posix = item
            result[actual] = CACHE.joinpath(*actual.split('/'))
            pending.append((actual, size, raw, posix))
        missing = [m for m in pending if self._cached(m[0], m[1]) is None]
        if not missing:
            return result
        with self.lock:
            # 双检：其它线程可能已经解压完成
            todo = [m for m in missing if self._cached(m[0], m[1]) is None]
            if todo:
                self._extract_batch(todo)
        for actual, *_ in pending:
            result[actual] = CACHE.joinpath(*actual.split('/'))
        return result

    def materialize(self, rel):
        self.require()
        item = self.index.get(rel.casefold())
        if item is None:
            raise FileNotFoundError(rel)
        return self.materialize_many([item[0]])[item[0]]

    def _extract_batch(self, todo):
        self.require()
        extractor = self.extractor
        if extractor is None:
            raise LibraryUnavailable('未找到可用的解压工具')
        STAGING.mkdir(parents=True, exist_ok=True)
        staging = STAGING / uuid.uuid4().hex
        staging.mkdir(parents=True)
        try:
            try:
                extractor.extract(self.archive, [m[2] for m in todo], staging)
            except ExtractorError as batch_error:
                if len(todo) == 1:
                    raise LibraryUnavailable(
                        f'从模型库压缩包解压文件失败：{todo[0][0]}。压缩包可能已损坏或磁盘空间不足（{batch_error}）。')
                # 批量失败时逐个解压，尽量保留可用文件并定位失败者
                for actual, size, raw, posix in todo:
                    try:
                        extractor.extract(self.archive, [raw], staging)
                    except ExtractorError as exc:
                        raise LibraryUnavailable(
                            f'从模型库压缩包解压文件失败：{actual}。压缩包可能已损坏或磁盘空间不足（{exc}）。')
            for actual, size, raw, posix in todo:
                target = self._cached(actual, size)
                if target is not None:
                    continue
                source = staging.joinpath(*posix.split('/'))
                if not source.is_file():
                    matches = [p for p in staging.rglob(Path(posix).name) if p.is_file()]
                    source = matches[0] if matches else source
                if not source.is_file():
                    raise LibraryUnavailable(f'解压后未找到模型文件：{actual}。压缩包内容可能已变化，请刷新页面重试。')
                if size is not None and source.stat().st_size != size:
                    raise LibraryUnavailable(f'解压校验失败：{actual} 的大小与压缩包记录不一致，压缩包可能已损坏。')
                dest = CACHE.joinpath(*actual.split('/'))
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, dest)
                if not dest.is_file() or (size is not None and dest.stat().st_size != size):
                    raise LibraryUnavailable(f'写入模型缓存失败：{dest}。请检查磁盘剩余空间与目录权限。')
        finally:
            _remove_tree(staging)


def _remove_tree(path):
    """清理临时解压目录；任何清理失败都不应影响已经完成的解压结果。"""
    try:
        shutil.rmtree(path)
        return
    except BaseException:
        pass
    for root, dirs, files in os.walk(path, topdown=False):
        for name in files:
            try: os.unlink(os.path.join(root, name))
            except OSError: pass
        for name in dirs:
            try: os.rmdir(os.path.join(root, name))
            except OSError: pass
    try: os.rmdir(path)
    except OSError: pass


LIBRARY = Library()
