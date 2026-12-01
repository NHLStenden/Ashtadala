"""Shared CSS and installer test fixtures."""
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import ashtadala as t


SHELL_SOURCE = ('#panel { background-color: #36363a; color: #ffffff; }\n'
                '.sample { background-color: st-mix(-st-accent-color, #28282c, 9%); '\
                'color: -st-accent-fg-color; border-color: #3584e4; }\n'
                '.other { background-color: #2e2e32; }\n'
                '.quick-settings .quick-toggle:checked { background-color: -st-accent-color; }\n'
                '.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked { background-color: st-mix(-st-accent-color, #ffffff, 85%); }\n') * 28


def declarations(css, selector):
    """Return declarations for an exact selector, independent of comments."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    return [body for head, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
            if selector in (s.strip() for s in head.split(','))]


def setup_installation(self):
    self.tmp = tempfile.TemporaryDirectory(prefix='ashtadala-tests-')
    self.addCleanup(self.tmp.cleanup)
    base = Path(self.tmp.name)
    self.paths = {'user_theme': base / 'data/themes' / t.THEME,
                  'icon_theme': base / 'data/icons' / t.papirus_icons.ICON_THEME,
                  'gtk_css': base / 'config/gtk-4.0/gtk.css',
                  'gtk_override': base / 'config/gtk-4.0/ashtadala-night.css',
                  'state': base / 'state/ashtadala/state.json'}
    self.paths['gtk_css'].parent.mkdir(parents=True)
    self.prior_css = ('@import url("not-ours.css");\n'
                      ':root { --custom-user-var: #abcdef; }\n').encode()
    self.paths['gtk_css'].write_bytes(self.prior_css)
    self.settings = {('org.gnome.desktop.interface','gtk-theme'): repr('Adwaita'),
                     ('org.gnome.desktop.interface','icon-theme'): repr('Adwaita'),
                     ('org.gnome.desktop.interface','color-scheme'): repr('default'),
                     ('org.gnome.desktop.interface','accent-color'): repr('blue'),
                     ('org.gnome.shell.extensions.user-theme','name'): repr(''),
                     ('org.gnome.shell','enabled-extensions'): repr(['example@test.org'])}
    self.patches = [
        mock.patch.object(t, 'paths', return_value=self.paths),
        mock.patch.object(t, 'native_preflight', return_value=None),
        mock.patch.object(t, 'stock_shell_resource', return_value=(SHELL_SOURCE, Path('/mock.gresource'))),
        mock.patch.object(t, 'hook_run'),
        mock.patch.object(t, 'flatpak_present', return_value=False),
        mock.patch.object(t.papirus_icons, 'find_papirus', return_value=None),
        mock.patch.object(t, 'gget', side_effect=lambda s,k: self.settings[(s,k)]),
        mock.patch.object(t, 'gset', side_effect=lambda s,k,v: self.settings.__setitem__((s,k),v)),
    ]
    for p in self.patches:
        p.start()
        self.addCleanup(p.stop)
