#!/usr/bin/env python3
"""Stage a Dusklight SD folder and optionally build a standalone code-only CIA."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from package_startup_candidate import dsp_mappings, load_segments

ROOT = Path(__file__).resolve().parents[2]
APP_PATH = Path('3ds/tp3ds')
LAUNCHER_NAME = 'tp3ds.3dsx'


def run(*command, cwd=None):
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)


def make_banner_audio(ffmpeg, source, destination):
    run(ffmpeg, '-nostdin', '-loglevel', 'error', '-n',
        '-i', source, '-map', '0:a:0', '-t', '3.01',
        '-map_metadata', '-1', '-ac', '2', '-ar', '32000', '-c:a', 'pcm_s16le', destination)
    with wave.open(str(destination), 'rb') as clip:
        if clip.getnframes() > 3 * clip.getframerate():
            raise ValueError('HOME Menu audio exceeds three seconds. Supply a shorter file for the CIA.')


def make_icon(args, tool, destination):
    run(tool, '--create', 'Dusklight 3DS', 'Experimental New Nintendo 3DS port',
        'Dusklight 3DS contributors', args.icon or ROOT / 'assets/3ds/icon-48.png',
        destination)


def make_cia(args, scratch, output):
    elf = args.build_dir / 'dusklight-native.elf'
    stripped = scratch / 'code.elf'
    run(args.objcopy, '--strip-debug', elf, stripped)
    if load_segments(elf) != load_segments(stripped):
        raise ValueError('Debug stripping changed the ARM load image')
    run(args.bannertool, 'makesmdh', '-s', 'Dusklight 3DS Debug' if args.debug_loadout else 'Dusklight 3DS',
        '-l', 'Experimental New Nintendo 3DS port', '-p', 'Dusklight 3DS contributors',
        '-i', args.icon or ROOT / 'assets/3ds/icon-48.png',
        '-f', 'visible,recordusage,new3ds', '-o', 'icon.smdh', cwd=scratch)
    banner_option = '-ci' if args.banner.suffix.lower() == '.cgfx' else '-i'
    run(args.bannertool, 'makebanner', banner_option, args.banner, '-a', 'banner.wav',
        '-o', 'banner.bnr', cwd=scratch)
    rsf = (ROOT / 'Source/platforms/3ds/dusklight-startup.rsf').read_text()
    if args.debug_loadout:
        rsf = rsf.replace('UniqueId: 0xD0510', 'UniqueId: 0xD0511')
        rsf = rsf.replace('Title: "DuskBoot"', 'Title: "DuskDebug"')
    if not args.compress:
        rsf = rsf.replace('EnableCompress: true', 'EnableCompress: false')
    (scratch / 'app.rsf').write_text(rsf)
    run(args.makerom, '-f', 'ncch', '-o', 'app.cxi', '-rsf', 'app.rsf',
        '-elf', 'code.elf', '-icon', 'icon.smdh', '-banner', 'banner.bnr', cwd=scratch)
    with (scratch / 'app.cxi').open('rb') as container:
        header = container.read(0x600)
    if len(header) < 0x600 or header[0x100:0x104] != b'NCCH':
        raise ValueError('makerom did not produce the expected NCCH application')
    if struct.unpack_from('<II', header, 0x1B0) != (0, 0):
        raise ValueError('The CIA application must use external SD data instead of RomFS')
    capabilities = struct.unpack_from('<28I', header, 0x570)
    kernel_flags = [word for word in capabilities if word & 0xFF800000 == 0xFF000000]
    if len(kernel_flags) != 1 or not kernel_flags[0] & 0x2000:
        raise ValueError('The CIA application lacks New 3DS core 2 permission')
    dsp_mappings(capabilities)
    run(args.makerom, '-f', 'cia', '-o', 'Dusklight.cia', '-content', 'app.cxi:0:0',
        cwd=scratch)
    shutil.copyfile(scratch / 'Dusklight.cia', output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='New export directory')
    game = parser.add_mutually_exclusive_group()
    game.add_argument('--iso', type=Path, help='Prepare data from your compatible GameCube disc image')
    game.add_argument('--bundle', type=Path, help='Verify and copy an existing zelda.twilight')
    parser.add_argument('--cia', action='store_true', help='Also generate Dusklight.cia beside the 3ds folder')
    parser.add_argument('--debug-loadout', action='store_true', help='Package a debug-loadout build with a separate title ID')
    parser.add_argument('--compress', action='store_true', help='Compress CIA executable code')
    parser.add_argument('--banner', type=Path, default=ROOT / 'assets/3ds/banner.png',
                        help='HOME Menu banner PNG or CGFX')
    parser.add_argument('--icon', type=Path, help='48x48 PNG for both launcher and CIA')
    parser.add_argument('--audio', type=Path, help='HOME Menu sound input, including Ogg')
    for tool, default in (('ffmpeg', 'ffmpeg'), ('bannertool', 'bannertool'),
                          ('makerom', 'makerom'), ('objcopy', 'arm-none-eabi-objcopy'),
                          ('smdhtool', 'smdhtool'), ('3dsxtool', '3dsxtool')):
        parser.add_argument('--' + tool, default=default)
    args = parser.parse_args()
    for name in ('build_dir', 'output', 'iso', 'bundle', 'banner', 'icon', 'audio'):
        path = getattr(args, name)
        if path is not None:
            setattr(args, name, path.resolve())
    if args.output.exists():
        parser.error('Choose a new output directory')
    required_tools = []
    if args.icon:
        if not args.icon.is_file():
            parser.error(f'Missing icon: {args.icon}')
        required_tools.extend(('smdhtool', '3dsxtool'))
    if args.cia:
        if args.audio is None:
            parser.error('--cia requires --audio')
        for path in (args.audio, args.banner, args.build_dir / 'dusklight-native.elf'):
            if not path.is_file():
                parser.error(f'Missing input: {path}')
        required_tools.extend(('ffmpeg', 'bannertool', 'makerom', 'objcopy'))
    for tool in required_tools:
        executable = shutil.which(getattr(args, tool))
        if not executable:
            parser.error(f'{tool} was not found. Pass its executable with --{tool}.')
        setattr(args, tool, Path(executable).resolve())
    launcher = args.build_dir / 'dusklight-native.3dsx'
    if not launcher.is_file():
        parser.error(f'Missing executable: {launcher}')
    elf = launcher.with_suffix('.elf')
    if args.icon and not elf.is_file():
        parser.error(f'Custom icon packaging requires the original ELF: {elf}')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.dusklight-export-', dir=args.output.parent) as tmp:
        scratch = Path(tmp)
        if args.cia:
            make_banner_audio(args.ffmpeg, args.audio, scratch / 'banner.wav')
        export = scratch / 'export'
        app = export / APP_PATH
        app.mkdir(parents=True)
        if args.icon:
            icon = scratch / 'launcher.smdh'
            make_icon(args, args.smdhtool, icon)
            run(getattr(args, '3dsxtool'), elf, app / LAUNCHER_NAME, '--smdh=' + str(icon))
        else:
            shutil.copyfile(launcher, app / LAUNCHER_NAME)
        packer = ROOT / 'Tools/3ds/twilight_pack.py'
        bundle = app / 'zelda.twilight'
        if args.iso:
            run(sys.executable, packer, '--input', args.iso, '--output', bundle)
        elif args.bundle:
            shutil.copyfile(args.bundle, bundle)
            run(sys.executable, packer, '--verify', bundle)
        if args.cia:
            make_cia(args, scratch, export / 'Dusklight.cia')
        export.rename(args.output)
    print(f'Copy {args.output / APP_PATH} into the SD card\'s 3ds folder.')
    if not (args.iso or args.bundle):
        print(f'Game data still needed at {APP_PATH / "zelda.twilight"} on the SD card.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
