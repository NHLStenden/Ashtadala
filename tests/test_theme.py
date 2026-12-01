import argparse
import ast
import contextlib
import io
import json
import tempfile
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ashtadala as t


SHELL_SOURCE = ('#panel { background-color: #36363a; color: #ffffff; }\n'
                '.sample { background-color: st-mix(-st-accent-color, #28282c, 9%); '\
                'color: -st-accent-fg-color; border-color: #3584e4; }\n'
                '.other { background-color: #2e2e32; }\n'
                '.quick-settings .quick-toggle:checked { background-color: -st-accent-color; }\n'
                '.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked { background-color: st-mix(-st-accent-color, #ffffff, 85%); }\n') * 28


class ColorTests(unittest.TestCase):
    def test_palette_and_accent(self):
        self.assertEqual(t.accent_choice('#EF9369'), '#ef9369')
        self.assertEqual(t.PALETTE['BG'], '#181c29')
        for color in ['#ef9369', '#ffffff', '#000000', '#8fa9fd', '#ff0000', '#0000ff']:
            self.assertGreaterEqual(t.contrast(color, t.accent_foreground(color)), 4.49)
        self.assertEqual(t.accent_foreground('#ef9369'), '#13161e')

    def test_mid_brightness_custom_accent_is_accessible(self):
        # Dark ink must meet the contrast target even near the crossover.
        for color in ('#7e69dd', '#7d7d7d', '#808080', '#ef9369'):
            self.assertGreaterEqual(t.contrast(color, t.accent_foreground(color)), 4.5)
        self.assertEqual(t.accent_foreground('#7e69dd'), '#000000')
        self.assertEqual(t.accent_foreground('#ef9369'), '#13161e')

    def test_gtk4_user_overlay_does_not_inject_light_mode_aliases(self):
        user_css = t.gtk4_override('#ef9369')
        self.assertIn('@media (prefers-color-scheme: dark)', user_css)
        self.assertIn('--accent-fg-color: #13161e;', user_css)
        self.assertNotIn('@define-color', user_css)
        # Legacy aliases are kept in the explicit dark GTK4 theme layer.
        theme_css = t.theme_files('#ef9369', SHELL_SOURCE)[0]['gtk-4.0/gtk.css'].decode()
        self.assertIn('@define-color accent_bg_color #ef9369;', theme_css)

    def test_gtk4_cards_use_palette_surface_in_both_layers(self):
        surface = t.PALETTE['SURFACE']
        for accent in ('#ef9369', '#8fa9fd'):
            overlay = t.gtk4_override(accent)
            self.assertIn(f'--card-bg-color: {surface};', overlay)
            self.assertNotIn('@define-color', overlay)
            files, _ = t.theme_files(accent, SHELL_SOURCE)
            for name in ('gtk-4.0/gtk.css', 'gtk-4.0/gtk-dark.css'):
                css = files[name].decode()
                self.assertIn(f'--card-bg-color: {surface};', css)
                self.assertIn(f'@define-color card_bg_color {surface};', css)
                self.assertNotIn('card_bg_color alpha(white, 0.08)', css)
        self.assertGreater(t.contrast(surface, '#ffffff'), 7)
        self.assertGreater(t.relative_luminance(surface), t.relative_luminance(t.PALETTE['PANEL']))

    def test_gtk3_suggested_buttons_do_not_show_adwaita_blue_gradient(self):
        for accent in (*t.ACCENTS.values(), '#7e69dd', '#808080', '#ffffff', '#000000'):
            values = t.tokens(accent)
            gtk3 = t.expand('gtk3.css', values)
            selector = ':not(.flat):not(.destructive-action):not(:disabled)'
            for state, token in (('', 'ACCENT'), (':hover', 'ACCENT_HOVER'),
                                 (':active', 'ACCENT_ACTIVE')):
                for cls in ('suggested-action', 'default'):
                    self.assertIn(f'button.{cls}{selector}{state}', gtk3)
                self.assertIn(f'background-color: {values[token]};\n  border-color: {values[token]};\n  color: {values[token + "_FG"]};', gtk3)
                self.assertGreaterEqual(t.contrast(values[token], values[token + '_FG']), 4.5)
            self.assertEqual(len({accent, values['ACCENT_HOVER'], values['ACCENT_ACTIVE']}), 3)
            self.assertIn('background-image: none;', gtk3)
        values = t.tokens('#ef9369')
        self.assertEqual(values['ACCENT_HOVER'], '#d98662')
        self.assertEqual(values['ACCENT_ACTIVE'], '#c37a5a')

    def test_gtk3_filechooser_focus_and_sidebar_selection(self):
        # GTK3 Adwaita's focused treeview rules can otherwise keep its blue.
        # PlacesSidebar child labels and images can separately force white.
        for accent in ('#ef9369', '#bc83ff', '#7e69dd'):
            gtk3 = t.expand('gtk3.css', t.tokens(accent))
            self.assertIn('treeview.view:selected:focus,', gtk3)
            self.assertIn('iconview.view:selected:focus,', gtk3)
            self.assertIn('placessidebar.sidebar row:selected:not(:disabled):not(:backdrop):not(:drop(active)):hover,', gtk3)
            self.assertIn('placessidebar.sidebar row:selected:not(:disabled):not(:drop(active)) label,', gtk3)
            self.assertIn('placessidebar.sidebar row:selected:not(:disabled):not(:drop(active)) image,', gtk3)
            self.assertIn('background-color: ' + accent + ';', gtk3)
            self.assertIn('color: ' + t.accent_foreground(accent) + ';', gtk3)
            self.assertGreaterEqual(t.contrast(accent, t.accent_foreground(accent)), 4.5)
            # No stale original Adwaita blue in the selection template.
            self.assertNotIn('#15539e', gtk3)
            self.assertNotIn('#215d9c', gtk3)

    def test_sampled_accent_contrast_and_dark_surface_contrast(self):
        # Sample the RGB space; keep the foreground algorithm valid beyond
        # the shipped peach and a few hand-picked alternate accents.
        for r in range(0, 256, 32):
            for g in range(0, 256, 32):
                for b in range(0, 256, 32):
                    color = f'#{r:02x}{g:02x}{b:02x}'
                    self.assertGreaterEqual(t.contrast(color, t.accent_foreground(color)), 4.5)
        for key in ('BG', 'DEEP', 'PANEL', 'SURFACE', 'HOVER'):
            self.assertGreaterEqual(t.contrast(t.PALETTE[key], '#ffffff'), 7.0)

    def test_invalid_accents_rejected(self):
        for color in ['orange', '#123', '#12345678', 'ffffff', '#abcdef;/*bad*/', '#g0abba']:
            with self.assertRaises(t.ThemeError):
                t.accent_choice(color)

    def test_gtk_css_layers(self):
        files, m = t.theme_files('#ef9369', SHELL_SOURCE)
        self.assertEqual(set(files), {'gtk-3.0/gtk.css', 'gtk-3.0/gtk-dark.css',
                           'gtk-4.0/gtk.css', 'gtk-4.0/gtk-dark.css',
                           'gnome-shell/gnome-shell.css', 'index.theme', 'palette.json'})
        gtk3 = files['gtk-3.0/gtk.css'].decode()
        gtk4 = files['gtk-4.0/gtk.css'].decode()
        self.assertIn('resource:///org/gtk/libgtk/theme/Adwaita/gtk-dark.css', gtk3)
        self.assertIn('resource:///org/gtk/libgtk/theme/Default/gtk-dark.css', gtk4)
        self.assertIn('--accent-bg-color: #ef9369', gtk4)
        self.assertIn('--window-bg-color: #181c29', gtk4)
        self.assertIn('window, dialog, popover {', gtk4)
        self.assertNotIn('--window-fg-color:', gtk4)
        self.assertNotIn('rgba(22, 22, 30, 0.96)', files['gnome-shell/gnome-shell.css'].decode())
        self.assertEqual(files['gtk-3.0/gtk.css'], files['gtk-3.0/gtk-dark.css'])
        self.assertEqual(files['gtk-4.0/gtk.css'], files['gtk-4.0/gtk-dark.css'])
        self.assertEqual(json.loads(files['palette.json'])['ACCENT'], '#ef9369')
        self.assertIn('@media (prefers-color-scheme: dark)', t.gtk4_override('#ef9369'))
        self.assertNotIn('userChrome', t.gtk4_override('#ef9369'))
        self.assertGreater(m['shell_replacements']['-st-accent-color'], 0)

    def test_shell_reuses_original_selectors_and_color_functions(self):
        css, changes = t.shell_recolor(SHELL_SOURCE, '#bc83ff')
        self.assertIn('st-mix(#bc83ff, #181c29, 9%)', css)
        self.assertIn('background-color: #232a40', css)
        self.assertIn('color: #ffffff;', css)  # Blur My Shell contrast must stay white
        self.assertNotIn('color: #becdf6', css)
        self.assertNotIn('-st-accent-color', css)
        self.assertNotIn('-st-accent-fg-color', css)
        self.assertEqual(changes['-st-accent-color'], 84)

    def test_quick_settings_checked_tiles_use_custom_accent_and_readable_fg(self):
        for accent in ('#ef9369', '#bc83ff', '#8fa9fd'):
            css, _ = t.shell_recolor(SHELL_SOURCE, accent)
            quick = css.split('Ashtadala Night managed Quick Settings')[1]
            self.assertIn('background-color: ' + accent + ';', quick)
            self.assertIn('color: ' + t.accent_foreground(accent) + ';', quick)
            self.assertIn('background-color: ' + t.tokens(accent)['SPLIT'] + ';', quick)
            self.assertIn('.quick-toggle-menu-button:checked:hover', quick)
            self.assertIn('.quick-toggle:checked:focus', quick)
            self.assertNotIn('#6f8396', quick)
            self.assertNotIn('#ed5b00', quick)
            # Native Shell focus rings are important; only the two filled
            # Quick Settings focus overrides may use the same priority.
            self.assertEqual(quick.count('!important'), 2)
            self.assertNotIn('#becdf6', quick)
            # Each selected button must have readable text, not white on peach.
            self.assertGreaterEqual(t.contrast(accent, t.accent_foreground(accent)), 4.5)
            self.assertLess(t.contrast(accent, '#ffffff'), 4.5) if accent == '#ef9369' else None

    def test_quick_settings_installed_css_structural_check(self):
        css, _ = t.shell_recolor(SHELL_SOURCE, '#ef9369')
        t.check_quick_settings_css(css, '#ef9369')
        with self.assertRaisesRegex(t.ThemeError, 'missing expected CSS'):
            t.check_quick_settings_css(css, '#bc83ff')
        with self.assertRaisesRegex(t.ThemeError, 'lacks the managed'):
            t.check_quick_settings_css(SHELL_SOURCE, '#ef9369')

    def test_quick_settings_refuses_nonmatching_shell_source(self):
        source = SHELL_SOURCE.replace('quick-toggle-menu-button', 'other-button')
        with self.assertRaisesRegex(t.ThemeError, 'Quick Settings selectors'):
            t.shell_recolor(source, '#ef9369')

    def test_reconfigure_updates_shell_tiles_not_only_gtk(self):
        first, _ = t.theme_files('#ef9369', SHELL_SOURCE)
        second, _ = t.theme_files('#bc83ff', SHELL_SOURCE)
        s1 = first['gnome-shell/gnome-shell.css'].decode().split('Ashtadala Night managed Quick Settings')[1]
        s2 = second['gnome-shell/gnome-shell.css'].decode().split('Ashtadala Night managed Quick Settings')[1]
        self.assertIn('background-color: #ef9369;', s1)
        self.assertIn('background-color: #bc83ff;', s2)
        self.assertNotIn('#ef9369', s2)
        self.assertNotEqual(s1, s2)
        self.assertIn('--accent-bg-color: #ef9369;', first['gtk-4.0/gtk.css'].decode())
        self.assertIn('--accent-bg-color: #bc83ff;', second['gtk-4.0/gtk.css'].decode())
        self.assertNotIn('#ef9369', second['gtk-4.0/gtk.css'].decode())

    def test_empty_gvariant_array(self):
        self.assertEqual(t.parse_gvariant_array('@as []'), [])
        self.assertEqual(t.parse_gvariant_array("['a@x']"), ['a@x'])

    def test_bad_shell_resource_fails_closed(self):
        for source in ['', '#panel { color: pink; }', 'a' * 3000]:
            with self.assertRaises(t.ThemeError):
                t.theme_files('#ef9369', source)

    def test_marked_import_preserves_user_data(self):
        original = '@import url("other.css");\nbutton { border-radius: 20px; }\n'
        managed = t.insert_import(original)
        self.assertTrue(managed.startswith(t.START))
        self.assertEqual(t.remove_import(managed), original)
        self.assertEqual(t.remove_import(t.insert_import(managed)), original)
        with self.assertRaises(t.ThemeError):
            t.remove_import(managed.replace(t.IMPORT, 'bad'))


class InstallationTests(unittest.TestCase):
    def setUp(self):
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

    def install(self, accent='#ef9369'):
        t.install(argparse.Namespace(accent=accent))

    def test_user_install_and_uninstall_exact_restore(self):
        self.install()
        state = t.read_state(self.paths['state'])
        self.assertEqual(state['format'], 4)
        self.assertTrue((self.paths['user_theme']/'gnome-shell/gnome-shell.css').is_file())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'slate'")
        self.assertIn(t.EXTENSION, ast.literal_eval(self.settings[('org.gnome.shell','enabled-extensions')]))
        self.assertIn(b'--accent-bg-color: #ef9369', self.paths['gtk_override'].read_bytes())
        self.assertEqual(t.remove_import(self.paths['gtk_css'].read_text()).encode(), self.prior_css)
        # User tweaks AFTER installation must survive uninstallation.
        with self.paths['gtk_css'].open('a') as f: f.write('button { outline-width: 9px; }\n')
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css + b'button { outline-width: 9px; }\n')
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'blue'")
        self.assertEqual(self.settings[('org.gnome.shell','enabled-extensions')], "['example@test.org']")

    def test_uninstall_restores_absence_of_original_gtk_css(self):
        self.paths['gtk_css'].unlink()
        self.install()
        self.assertFalse(t.read_state(self.paths['state'])['gtk_css_existed'])
        self.assertTrue(self.paths['gtk_css'].exists())
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['gtk_css'].exists())

    def test_added_extensions_survive_uninstall(self):
        self.install()
        self.settings[('org.gnome.shell','enabled-extensions')] = repr(['example@test.org', t.EXTENSION, 'newuser@extension'])
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.settings[('org.gnome.shell','enabled-extensions')], repr(['example@test.org', 'newuser@extension']))

    def test_platform_accent_remains_slate_when_reconfiguring(self):
        self.install('#ef9369')
        state = t.read_state(self.paths['state'])
        self.assertEqual(state['accent'], '#ef9369')
        self.install('#9141ac')
        new = t.read_state(self.paths['state'])
        self.assertEqual(new['accent'], '#9141ac')
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'slate'")
        t.uninstall(argparse.Namespace())

    def test_upgrade_replaces_old_close_colors_in_all_gtk_layers(self):
        # Reproduce an intact installation with the screenshot's old gold.
        with mock.patch.dict(t.PALETTE, {'CLOSE': '#cdaa45'}):
            self.install('#fb996c')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Theme files: valid', out.getvalue())
        self.assertIn('GTK styles differ from this source', out.getvalue())
        self.assertIn('#eec651 #f8d05c #e4bc46', out.getvalue())
        self.install(None)
        for path in [*(self.paths['user_theme'] / f'gtk-{v}.0/{name}'
                       for v in (3, 4) for name in ('gtk.css', 'gtk-dark.css')),
                     self.paths['gtk_override']]:
            css = path.read_text()
            self.assertNotIn('#cdaa45', css)
            self.assertIn('background-color: #eec651;', css)
        self.assertEqual(t.read_state(self.paths['state'])['accent'], '#fb996c')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('GTK styles: current on disk', out.getvalue())
        self.assertIn('GTK4 user import: valid', out.getvalue())
        self.assertIn('Additional GTK4 user CSS exists', out.getvalue())
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)

    def test_diagnose_reports_missing_import_and_modified_overlay(self):
        self.install()
        self.paths['gtk_css'].write_bytes(self.prior_css)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Managed GTK4 import missing', out.getvalue())
        self.paths['gtk_override'].write_text('/* replaced */')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('GTK styles differ from this source', out.getvalue())
        self.assertIn('GTK4 override was modified or removed', out.getvalue())

    def test_diagnose_reports_shell_source_change_without_writes(self):
        self.install()
        shell = self.paths['user_theme'] / 'gnome-shell/gnome-shell.css'
        before = shell.read_bytes(), self.paths['state'].read_bytes(), self.settings.copy()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Shell styles: current on disk', out.getvalue())
        out = io.StringIO()
        with mock.patch.object(t, 'stock_shell_resource', return_value=(SHELL_SOURCE + '\n/* upstream update */', Path('/mock.gresource'))), contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('GNOME Shell source differs', out.getvalue())
        self.assertIn('Shell styles differ from this source', out.getvalue())
        self.assertEqual((shell.read_bytes(), self.paths['state'].read_bytes(), self.settings), before)

    def test_diagnose_reports_unverifiable_shell_source(self):
        self.install()
        out = io.StringIO()
        with mock.patch.object(t, 'stock_shell_resource', side_effect=t.ThemeError('resource unavailable')), contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Shell styles: unable to verify: resource unavailable', out.getvalue())
        self.assertIn('GTK4 user import: valid', out.getvalue())

    def test_diagnose_detects_shell_template_change(self):
        original = t.expand
        def old_expand(name, values):
            return original(name, values) + ('\n/* older overrides */' if name == 'shell-extra.css' else '')
        with mock.patch.object(t, 'expand', side_effect=old_expand):
            self.install()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Theme files: valid', out.getvalue())
        self.assertIn('Shell styles differ from this source', out.getvalue())
        self.assertNotIn('GNOME Shell source differs', out.getvalue())

    def test_reconfigure_and_upgrade_preserves_original_settings(self):
        self.install('#ef9369')
        self.install('#bc83ff')
        state = t.read_state(self.paths['state'])
        self.assertEqual(state['settings']['org.gnome.desktop.interface/accent-color']['old'], "'blue'")
        self.assertEqual(state['accent'], '#bc83ff')
        self.assertIn('--accent-bg-color: #bc83ff', self.paths['gtk_override'].read_text())
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.settings[('org.gnome.desktop.interface','gtk-theme')], "'Adwaita'")

    def test_in_place_rebuild_and_rollback_state(self):
        self.install('#ef9369')
        old = t.read_state(self.paths['state'])
        old_theme = (self.paths['user_theme'] / 'gnome-shell/gnome-shell.css').read_text()
        self.install('#bc83ff')
        new = t.read_state(self.paths['state'])
        new_theme = (self.paths['user_theme'] / 'gnome-shell/gnome-shell.css').read_text()
        self.assertEqual(old['format'], new['format'])
        self.assertEqual(old['settings']['org.gnome.desktop.interface/gtk-theme']['old'],
                         new['settings']['org.gnome.desktop.interface/gtk-theme']['old'])
        self.assertNotEqual(old_theme, new_theme)
        t.check_quick_settings_css(new_theme, '#bc83ff')
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'blue'")

    def test_uninstaller_preserves_modified_theme_outside_active_paths(self):
        self.install()
        f = self.paths['user_theme'] / 'gtk-3.0/gtk.css'
        f.write_text('user modified stylesheet')
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertFalse(self.paths['state'].exists())
        backup = list(self.paths['state'].parent.parent.glob('ashtadala-cleanup-backups/*/Ashtadala-Night/gtk-3.0/gtk.css'))
        self.assertEqual(len(backup), 1)
        self.assertEqual(backup[0].read_text(), 'user modified stylesheet')
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)

    def test_user_modified_settings_are_preserved(self):
        self.install()
        self.settings[('org.gnome.desktop.interface', 'accent-color')] = "'green'"
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'green'")

    def test_install_collision_fails_before_change(self):
        self.paths['user_theme'].mkdir(parents=True)
        (self.paths['user_theme']/'my-own-file.txt').write_text('keep')
        with self.assertRaises(t.ThemeError):
            self.install()
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertFalse(self.paths['state'].exists())
        self.assertTrue((self.paths['user_theme']/'my-own-file.txt').exists())

    def test_rejects_old_state_without_mutation(self):
        self.install()
        state = t.read_state(self.paths['state'])
        state['format'] = 3
        self.paths['state'].write_text(json.dumps(state))
        with self.assertRaisesRegex(t.ThemeError, 'Unsupported installation state format'):
            self.install('blue')
        self.assertTrue(self.paths['user_theme'].exists())

    def test_flatpak_global_override_restores_exactly_and_preserves_local_apps(self):
        self.paths['flatpak_fake'] = self.paths['state'].parent / 'flatpak-global'
        original = b'[Context]\nfilesystems=xdg-download;\n'
        self.paths['flatpak_fake'].parent.mkdir(parents=True, exist_ok=True)
        self.paths['flatpak_fake'].write_bytes(original)
        def fake_apply():
            self.paths['flatpak_fake'].write_bytes(b'[Context]\nfilesystems=xdg-download;xdg-config/gtk-4.0:ro;xdg-data/themes:ro;\n')
        with mock.patch.object(t, 'flatpak_present', return_value=True), mock.patch.object(t, 'flatpak_preflight'), mock.patch.object(t, 'flatpak_path', return_value=self.paths['flatpak_fake']), mock.patch.object(t, 'flatpak_apply', side_effect=fake_apply):
            args = argparse.Namespace(accent='#ef9369')
            t.install(args)
            self.assertTrue(t.read_state(self.paths['state'])['flatpak_enabled'])
            t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['flatpak_fake'].read_bytes(), original)

    def test_flatpak_modified_after_install_removes_only_our_grants(self):
        fp = self.paths['state'].parent / 'flatpak-global'
        fp.parent.mkdir(parents=True, exist_ok=True)
        def fake_apply():
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;\n')
        with mock.patch.object(t, 'flatpak_present', return_value=True), mock.patch.object(t, 'flatpak_preflight'), mock.patch.object(t, 'flatpak_path', return_value=fp), mock.patch.object(t, 'flatpak_apply', side_effect=fake_apply):
            t.install(argparse.Namespace(accent='#ef9369'))
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;xdg-download;\n')
            t.uninstall(argparse.Namespace())
        self.assertEqual(fp.read_text(), '[Context]\nfilesystems=xdg-download;\n')

    def test_flatpak_failure_after_change_rolls_back(self):
        fp = self.paths['state'].parent / 'flatpak-global'
        fp.parent.mkdir(parents=True, exist_ok=True)
        before = b'[Context]\nfilesystems=xdg-download;\n'
        fp.write_bytes(before)
        def partial_fail():
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;\n')
            raise t.ThemeError('Simulated Flatpak command failing after write')
        with mock.patch.object(t, 'flatpak_present', return_value=True), mock.patch.object(t, 'flatpak_preflight'), mock.patch.object(t, 'flatpak_path', return_value=fp), mock.patch.object(t, 'flatpak_apply', side_effect=partial_fail):
            with self.assertRaises(t.ThemeError):
                t.install(argparse.Namespace(accent='#ef9369'))
        self.assertEqual(fp.read_bytes(), before)
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['state'].exists())

    def test_flatpak_reconfigure_keeps_original_snapshot(self):
        fp = self.paths['state'].parent / 'flatpak-global'
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text('[Context]\nfilesystems=xdg-download;\n')
        def apply():
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;xdg-download;\n')
        with mock.patch.object(t, 'flatpak_present', return_value=True), mock.patch.object(t, 'flatpak_preflight'), mock.patch.object(t, 'flatpak_path', return_value=fp), mock.patch.object(t, 'flatpak_apply', side_effect=apply):
            t.install(argparse.Namespace(accent='#ef9369'))
            t.install(argparse.Namespace(accent='#bc83ff'))
            self.assertTrue(t.read_state(self.paths['state'])['flatpak_enabled'])
            t.uninstall(argparse.Namespace())
        self.assertEqual(fp.read_text(), '[Context]\nfilesystems=xdg-download;\n')

    def test_flatpak_restores_previous_permission_and_keeps_new_settings(self):
        fp = self.paths['state'].parent / 'flatpak-global'
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0;xdg-data/themes:ro;\n')
        def apply():
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;xdg-data/themes:ro;\n')
        with mock.patch.object(t, 'flatpak_present', return_value=True), mock.patch.object(t, 'flatpak_preflight'), mock.patch.object(t, 'flatpak_path', return_value=fp), mock.patch.object(t, 'flatpak_apply', side_effect=apply):
            self.install()
            fp.write_text('[Context]\nfilesystems=xdg-config/gtk-4.0:ro;xdg-data/themes:ro;xdg-download;\n[Environment]\nEXAMPLE=yes\n')
            t.uninstall(argparse.Namespace())
        self.assertEqual(fp.read_text(), '[Context]\nfilesystems=xdg-config/gtk-4.0;xdg-data/themes:ro;xdg-download;\n[Environment]\nEXAMPLE=yes\n')

    def test_flatpak_preserves_grant_changed_by_user_and_escaped_entries(self):
        fp = self.paths['state'].parent / 'flatpak-global'
        fp.parent.mkdir(parents=True, exist_ok=True)
        raw = b'[Context]\nfilesystems=xdg-config/gtk-4.0:rw;xdg-data/themes:ro;/path/with\\;semicolon;\n[Environment]\nEXAMPLE=yes\n'
        fp.write_bytes(raw)
        with mock.patch.object(t, 'flatpak_path', return_value=fp):
            t.restore_flatpak_permissions({'flatpak_old': None, 'flatpak_written_sha': 'different'})
        self.assertEqual(fp.read_bytes(), raw.replace(b'xdg-data/themes:ro;', b''))

    def test_uninstall_without_state_cleans_identifiable_components(self):
        self.install()
        self.paths['state'].unlink()
        defaults = {('org.gnome.desktop.interface', 'gtk-theme'): "'Adwaita'",
                    ('org.gnome.shell.extensions.user-theme', 'name'): "''"}
        with mock.patch.object(t, 'greset', side_effect=lambda s, k: self.settings.__setitem__((s,k),defaults[s,k])):
            with self.assertRaisesRegex(t.ThemeError, 'installation state is missing'):
                t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Adwaita'")
        # We cannot infer whether these shared preferences existed before installation.
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'slate'")
        t.uninstall(argparse.Namespace())  # no identifiable components remain

    def test_uninstall_missing_css_and_missing_theme_is_retryable(self):
        self.install()
        self.paths['gtk_css'].unlink()
        (self.paths['user_theme'] / 'gtk-3.0/gtk.css').unlink()
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['state'].exists())
        t.uninstall(argparse.Namespace())

    def test_uninstall_failure_preserves_state_and_continues(self):
        self.install()
        original_set = t.gset
        def fail(schema, key, value):
            if key == 'accent-color':
                raise t.ThemeError('simulated settings failure')
            return original_set(schema, key, value)
        with mock.patch.object(t, 'hook_run', side_effect=t.ThemeError('simulated hook failure')), mock.patch.object(t, 'gset', side_effect=fail):
            with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
                t.uninstall(argparse.Namespace())
        self.assertTrue(self.paths['state'].exists())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Adwaita'")
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'blue'")

    def test_uninstall_malformed_import_preserves_it_but_cleans_other_components(self):
        self.install()
        modified = self.paths['gtk_css'].read_text().replace(t.IMPORT, '@import url("custom.css");')
        self.paths['gtk_css'].write_text(modified)
        with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
            t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['gtk_css'].read_text(), modified)
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertTrue(self.paths['state'].exists())
        self.paths['gtk_css'].write_bytes(self.prior_css)
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['state'].exists())

    def test_uninstall_exact_import_without_markers(self):
        self.install()
        self.paths['gtk_css'].write_bytes((t.IMPORT + '\n').encode() + self.prior_css)
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)

    def test_uninstall_unrecognized_orphan_does_not_delete_user_files(self):
        self.paths['user_theme'].mkdir(parents=True)
        extra = self.paths['user_theme'] / 'user.txt'
        extra.write_text('my data')
        with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
            t.uninstall(argparse.Namespace())
        self.assertEqual(extra.read_text(), 'my data')

    def test_diagnose_without_state_reports_components_and_hook(self):
        self.install()
        self.paths['state'].unlink()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t.diagnose()
        self.assertIn('Untracked component:', out.getvalue())
        self.assertIn('Untracked GTK4 import:', out.getvalue())
        t.hook_run.assert_any_call('status')

    def test_install_journal_survives_failed_rollback(self):
        original_set = t.gset
        def fail(schema, key, value):
            self.assertTrue(t.read_state(self.paths['state'])['pending'])
            if key == 'gtk-theme' and value == "'Adwaita'":
                raise t.ThemeError('rollback denied')
            original_set(schema, key, value)
            if key == 'color-scheme' and value == "'prefer-dark'":
                raise t.ThemeError('failed after setting changed')
        with mock.patch.object(t, 'gset', side_effect=fail):
            with self.assertRaisesRegex(t.ThemeError, 'failed after setting changed'):
                self.install()
        self.assertTrue(t.read_state(self.paths['state'])['pending'])
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'color-scheme')], "'default'")
        with self.assertRaisesRegex(t.ThemeError, 'Incomplete installation'):
            self.install()
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Adwaita'")

    def test_rollback_failure_does_not_skip_other_files(self):
        original_restore = t.restore_snapshot
        def restore(path, raw):
            if path == self.paths['gtk_css']:
                raise t.ThemeError('GTK CSS restore denied')
            return original_restore(path, raw)
        def fail(*args):
            if args[0] == 'install':
                raise t.ThemeError('hook failed')
        with mock.patch.object(t, 'restore_snapshot', side_effect=restore), mock.patch.object(t, 'hook_run', side_effect=fail):
            with self.assertRaisesRegex(t.ThemeError, 'hook failed'):
                self.install()
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertTrue(t.read_state(self.paths['state'])['pending'])
        t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertFalse(self.paths['state'].exists())

    def test_corrupt_state_does_not_block_identifiable_cleanup(self):
        self.install()
        self.paths['state'].write_text('{broken json')
        defaults = {('org.gnome.desktop.interface', 'gtk-theme'): "'Adwaita'",
                    ('org.gnome.shell.extensions.user-theme', 'name'): "''"}
        with mock.patch.object(t, 'greset', side_effect=lambda s,k: self.settings.__setitem__((s,k), defaults[s,k])):
            with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
                t.uninstall(argparse.Namespace())
        self.assertEqual(self.paths['state'].read_text(), '{broken json')
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)

    def test_setting_command_success_without_change_is_detected(self):
        self.install()
        original_set = t.gset
        def ignore_accent(schema, key, value):
            if key != 'accent-color':
                original_set(schema, key, value)
        with mock.patch.object(t, 'gset', side_effect=ignore_accent):
            with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
                t.uninstall(argparse.Namespace())
        self.assertTrue(t.read_state(self.paths['state'])['pending'])
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'slate'")
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'accent-color')], "'blue'")

    def test_staging_preserves_original_if_both_renames_fail(self):
        self.install()
        original = (self.paths['user_theme'] / 'palette.json').read_bytes()
        rename = Path.rename
        def fail_replacement(path, target):
            if Path(target) == self.paths['user_theme']:
                raise OSError('simulated rename failure')
            return rename(path, target)
        with mock.patch.object(Path, 'rename', fail_replacement):
            with self.assertRaisesRegex(t.ThemeError, 'original retained'):
                self.install('blue')
        self.assertTrue(t.read_state(self.paths['state'])['pending'])
        copies = list(self.paths['user_theme'].parent.glob('.ashtadala-*/old/palette.json'))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_bytes(), original)
        t.uninstall(argparse.Namespace())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(copies[0].read_bytes(), original)

    def test_failure_during_settings_write_rolls_back_files(self):
        original_set = t.gset
        calls = 0
        def fail_after_one(schema,key,value):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise t.ThemeError('Simulated GSettings failure')
            return original_set(schema,key,value)
        with mock.patch.object(t, 'gset', side_effect=fail_after_one):
            with self.assertRaises(t.ThemeError):
                self.install()
        self.assertFalse(self.paths['state'].exists())
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['gtk_override'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)


if __name__ == '__main__':
    unittest.main()
