import argparse
import ast
import contextlib
import io
from pathlib import Path
import unittest
from unittest import mock

from support import t, SHELL_SOURCE, setup_installation


class InstallerInputTests(unittest.TestCase):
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
        setup_installation(self)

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

    def test_uninstall_unrecognized_orphan_does_not_delete_user_files(self):
        self.paths['user_theme'].mkdir(parents=True)
        extra = self.paths['user_theme'] / 'user.txt'
        extra.write_text('my data')
        with self.assertRaisesRegex(t.ThemeError, 'Uninstall incomplete'):
            t.uninstall(argparse.Namespace())
        self.assertEqual(extra.read_text(), 'my data')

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


class NativeAccentTests(unittest.TestCase):
    def setUp(self):
        setup_installation(self)
        self.hook = t.hook_run

    def test_hook_installs_and_reconfigures_with_theme(self):
        t.install(argparse.Namespace(accent='blue'))
        self.hook.assert_any_call('check')
        self.hook.assert_any_call('install', '#90aafa')
        self.assertEqual(t.read_state(self.paths['state'])['format'], 4)
        self.assertEqual(self.settings[('org.gnome.desktop.interface','accent-color')], "'slate'")
        self.hook.reset_mock()
        t.install(argparse.Namespace(accent='peach'))
        self.hook.assert_any_call('install', '#fb996c')
        self.assertIn('background-color: #fb996c', (self.paths['user_theme'] / 'gnome-shell/gnome-shell.css').read_text())
        self.hook.reset_mock()
        t.uninstall(argparse.Namespace())
        self.hook.assert_called_once_with('uninstall')
        self.assertEqual(self.settings[('org.gnome.desktop.interface','accent-color')], "'blue'")

    def test_hook_failure_rolls_back_all_managed_files(self):
        def fail(*args):
            if args == ('install', '#90aafa'):
                raise t.ThemeError('simulated hook failure')
        self.hook.side_effect = fail
        with self.assertRaisesRegex(t.ThemeError, 'simulated hook failure'):
            t.install(argparse.Namespace(accent='blue'))
        self.hook.assert_any_call('uninstall')
        self.assertFalse(self.paths['user_theme'].exists())
        self.assertFalse(self.paths['state'].exists())
        self.assertEqual(self.paths['gtk_css'].read_bytes(), self.prior_css)
        self.assertEqual(self.settings[('org.gnome.desktop.interface','accent-color')], "'blue'")

    def test_preflight_failure_never_writes_files(self):
        self.hook.side_effect = t.ThemeError('conflicting LD_PRELOAD')
        with self.assertRaisesRegex(t.ThemeError, 'conflicting'):
            t.install(argparse.Namespace(accent='green'))
        self.assertFalse(self.paths['user_theme'].exists())



if __name__ == '__main__':
    unittest.main()
