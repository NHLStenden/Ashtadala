#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create a new GNOME Terminal profile; never modify existing profiles/default."""
import argparse
import os
import shutil
import sys
import uuid
from ashtadala import PALETTE, ACCENTS, oklch, parse_gvariant_array, gget, gset, gschema_exists, run, ThemeError
from ashtadala_colors import accent_coordinates, HUES

LIST = 'org.gnome.Terminal.ProfilesList'
PROFILE = 'org.gnome.Terminal.Legacy.Profile'
PATH = '/org/gnome/terminal/legacy/profiles:/'


def terminal_colors():
    # ANSI order: black, red, green, yellow, blue, magenta, cyan, white.
    roles = ('red', 'green', 'yellow', 'blue', 'purple', 'cyan')
    normal = [PALETTE['DEEP'], *(ACCENTS[r] for r in roles), oklch(.88, .025, 270)]
    bright = [oklch(.61, .035, 270), *(oklch(L + .07, C * .70, H) for L, C, H in (accent_coordinates(HUES[r]) for r in roles)), '#ffffff']
    return {'background-color': PALETTE['DEEP'], 'foreground-color': normal[-1],
            'palette': normal + bright, 'use-theme-colors': False,
            'bold-color-same-as-fg': True,
            'highlight-colors-set': True, 'highlight-background-color': ACCENTS['red'],
            'highlight-foreground-color': PALETTE['DEEP'],
            'cursor-colors-set': True, 'cursor-background-color': ACCENTS['cyan'],
            'cursor-foreground-color': PALETTE['DEEP']}


def create_profile():
    if os.geteuid() == 0:
        raise ThemeError('Run as your desktop user, not sudo')
    if not os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
        raise ThemeError('Run in your logged-in GNOME session')
    if not gschema_exists(LIST):
        raise ThemeError('GNOME Terminal profiles schema not found')
    if not shutil.which('dconf'):
        raise ThemeError('dconf is required for safe profile rollback')
    old = gget(LIST, 'list')
    ids = parse_gvariant_array(old)
    for ident in ids:
        schema = PROFILE + ':' + PATH + ':' + ident + '/'
        if gget(schema, 'visible-name') == "'Ashtadala Night'":
            raise ThemeError('An Ashtadala Night profile already exists; use or remove it in Terminal Preferences')
    ident = str(uuid.uuid4())
    schema = PROFILE + ':' + PATH + ':' + ident + '/'
    values = {'visible-name': 'Ashtadala Night', **terminal_colors()}
    # Preflight schema/key availability before writing anything.
    keys = run(['gsettings', 'list-keys', schema]).stdout.decode().splitlines()
    if not set(values).issubset(keys):
        raise ThemeError('Installed GNOME Terminal has incompatible profile keys')
    try:
        for key, value in values.items():
            variant = str(value).lower() if isinstance(value, bool) else repr(value)
            gset(schema, key, variant)
        if gget(LIST, 'list') != old:
            raise ThemeError('Profile list changed concurrently; retry')
        gset(LIST, 'list', repr(ids + [ident]))
    except (OSError, ThemeError):
        # Only reset the newly generated UUID; never reset existing profiles.
        run(['dconf', 'reset', '-f', PATH + ':' + ident + '/'], check=False)
        raise
    print('Created Ashtadala Night. Select it in Terminal Preferences or set it as default there.')
    print('Remove it using Terminal Preferences; existing profiles are unchanged.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--print', action='store_true', dest='show', help='Print colors without writing settings')
    args = parser.parse_args()
    if args.show:
        import json
        print(json.dumps(terminal_colors(), indent=2))
        return 0
    try:
        create_profile()
    except (ThemeError, OSError, ValueError) as e:
        print('ERROR:', e, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
