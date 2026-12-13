"""Read the persisted configuration of a stopped 24Fa QEMU appliance."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import struct
import subprocess
import time
from xml.etree import ElementTree as ET


SECTOR = 512
MAX_IOS = 1024 * 1024
MAX_XML = 8 * 1024 * 1024
QEMU_IMG = '/usr/bin/qemu-img'
QEMU_STORAGE = '/usr/bin/qemu-storage-daemon'
IMAGE_ROOT = Path('/opt/gns3/images/QEMU')


class Unavailable(ValueError):
    """The saved configuration could not be established."""


def command(args, maximum, *, source=None, timeout=5):
    deadline = time.monotonic() + timeout
    output = bytearray()
    with subprocess.Popen(args, stdin=source if source is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    if not selector.select(max(0, deadline - time.monotonic())):
                        raise Unavailable('read_timeout')
                    chunk = os.read(proc.stdout.fileno(), min(65536, maximum + 1 - len(output)))
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > maximum:
                        raise Unavailable('unexpected_size')
            if proc.wait(timeout=max(0, deadline - time.monotonic())):
                raise Unavailable('read_failed')
        finally:
            if proc.poll() is None:
                proc.kill()
    return bytes(output)


def chain_for(disk):
    chain = json.loads(command([QEMU_IMG, 'info', '--output=json', '--backing-chain', str(disk)], 65536))
    paths = tuple(Path(layer['filename']) for layer in chain)
    if not paths or paths[0] != disk or len(paths) > 4:
        raise Unavailable('unexpected_disk_chain')
    for path in paths[1:]:
        if not path.is_absolute() or not path.resolve(strict=True).is_relative_to(IMAGE_ROOT):
            raise Unavailable('unexpected_backing_image')
    if any(layer['format'] != 'qcow2' or layer.get('dirty-flag') for layer in chain):
        raise Unavailable('unsupported_disk_format')
    return paths


def chain_stamp(paths):
    stamps = []
    for path in paths:
        info = path.stat()
        stamps.append((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    return tuple(stamps)


def block(driver, name, **options):
    return {'driver': driver, 'node-name': name, **options}


@contextmanager
def export_image(disk, mount, *, partition=None, scratch=None):
    layers = [block('file', 'source', filename=str(disk), **{'read-only': True}),
              block('qcow2', 'original', file='source', **{'read-only': True})]
    target = 'original'
    if scratch is not None:
        command([QEMU_IMG, 'create', '-q', '-f', 'qcow2', '-F', 'qcow2',
                 '-b', str(disk), str(scratch)], 8192)
        layers.extend([block('file', 'scratch', filename=str(scratch)),
                       block('qcow2', 'copy', file='scratch', backing='original')])
        target = 'copy'
    if partition is not None:
        offset, size = partition
        layers.append(block('raw', 'slice', file=target, offset=offset, size=size,
                            **{'read-only': scratch is None}))
        target = 'slice'
    args = [QEMU_STORAGE]
    for layer in layers:
        args.extend(('--blockdev', json.dumps(layer)))
    writable = 'on' if scratch is not None else 'off'
    args.extend(('--export', f'type=fuse,id=config,node-name={target},mountpoint={mount},writable={writable}'))
    mount.touch(exist_ok=False)
    with subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            deadline = time.monotonic() + 3
            while not mount.stat().st_size:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise Unavailable('image_locked_or_unavailable')
                time.sleep(.025)
            yield mount
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            if os.path.ismount(mount):
                command(['/usr/bin/fusermount3', '-u', str(mount)], 8192, timeout=2)
            mount.unlink(missing_ok=True)


def read_at(image, offset, length):
    with image.open('rb', buffering=0) as source:
        source.seek(offset)
        data = source.read(length)
    if len(data) != length:
        raise Unavailable('truncated_disk')
    return data


def partitions(image, sector=0):
    header = read_at(image, sector * SECTOR, SECTOR)
    if header[-2:] != b'\x55\xaa':
        raise Unavailable('invalid_partition_table')
    return [struct.unpack_from('<B3xII', header, 450 + 16 * index) for index in range(4)]


def one_partition(rows, types):
    matches = [(begin, length) for kind, begin, length in rows if kind in types and begin and length]
    if len(matches) != 1:
        raise Unavailable('unexpected_partition_layout')
    return matches[0]


def decompress_ios(payload, size):
    if not payload.startswith(b'\x1f\x9d') or not 1 <= size <= MAX_IOS:
        raise Unavailable('unsupported_ios_compression')
    with os.fdopen(os.memfd_create('configcache-ios'), 'w+b') as source:
        source.write(payload)
        source.seek(0)
        config = command(['/usr/bin/gzip', '-dc'], size, source=source)
    if len(config) != size:
        raise Unavailable('invalid_uncompressed_size')
    return config


def ios_config(nvram):
    if len(nvram) < 36:
        raise Unavailable('truncated_nvram')
    magic, encoding = struct.unpack_from('>HH', nvram)
    start, end, size = struct.unpack_from('>III', nvram, 8)
    if magic != 0xABCD or encoding not in (1, 2) or end - start != size or not 1 <= size <= len(nvram) - 36:
        raise Unavailable('invalid_nvram_header')
    config = nvram[36:36 + size]
    if encoding == 2:
        config = decompress_ios(config, struct.unpack_from('>I', nvram, 32)[0])
    if not re.search(rb'(?m)^version \d', config) or not re.search(rb'(?m)^hostname [-\w]+\s*$', config) or not config.rstrip().endswith(b'\nend'):
        raise Unavailable('invalid_startup_config')
    return config


def ios_signature(nvram):
    return hashlib.md5(ios_config(nvram), usedforsecurity=False).hexdigest()


def pan_partition(image):
    extended, extended_size = one_partition(partitions(image), (5, 15))
    begin, size = one_partition(partitions(image, extended), (0x83,))
    if begin + size > extended_size:
        raise Unavailable('invalid_extended_partition')
    return ((extended + begin) * SECTOR, size * SECTOR)


def pan_journal_pending(image, offset=0):
    superblock = read_at(image, offset + 1024, 1024)
    magic, state = struct.unpack_from('<HH', superblock, 56)
    if magic != 0xEF53 or state != 1 or superblock[120:136].rstrip(b'\0') != b'pancfg':
        raise Unavailable('unrecognized_pancfg_filesystem')
    return bool(struct.unpack_from('<I', superblock, 96)[0] & 4)


def pan_signature(raw):
    if b'<!' in raw:
        raise Unavailable('unsupported_saved_xml')
    root = ET.fromstring(raw)
    if root.tag != 'config' or not root.get('version') or root.find('devices/entry') is None:
        raise Unavailable('invalid_saved_xml')
    for element in root.iter():
        if len(element) and element.text is not None and not element.text.strip():
            element.text = None
        if element.tail is not None and not element.tail.strip():
            element.tail = None
    canonical = ET.canonicalize(ET.tostring(root, encoding='unicode'))
    return hashlib.sha256(canonical.encode()).hexdigest()


def read_config(disk, platform, work):
    if platform not in ('cisco', 'pan'):
        raise Unavailable('unknown_platform')
    mount = work / 'image'
    with export_image(disk, mount) as image:
        if platform == 'cisco':
            begin, _ = one_partition(partitions(image), (0x0B, 0x0C))
            nvram = command(['/usr/bin/mcopy', '-i', f'{image}@@{begin * SECTOR}',
                             '::/nvram', '-'], MAX_IOS)
            return ios_config(nvram)
        partition = pan_partition(image)
        recover = pan_journal_pending(image, partition[0])

    # The original always stays read-only. Replaying a committed ext journal
    # in a private RAM overlay makes the comparison reflect the next boot.
    scratch = work / 'journal.qcow2' if recover else None
    with export_image(disk, mount, partition=partition, scratch=scratch) as image:
        if recover:
            command(['/usr/sbin/e2fsck', '-p', '-E', 'journal_only', str(image)], 32768, timeout=10)
        if pan_journal_pending(image):
            raise Unavailable('journal_replay_incomplete')
        raw = command(['/usr/sbin/debugfs', '-R',
                       'cat /mgmt/saved-configs/running-config.xml', str(image)], MAX_XML)
        pan_signature(raw)
        return raw


def disk_signature(disk, platform, work):
    raw = read_config(disk, platform, work)
    if platform == 'cisco':
        return hashlib.md5(raw, usedforsecurity=False).hexdigest()
    return pan_signature(raw)
