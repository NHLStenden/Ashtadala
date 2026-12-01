"""Terminal palette and profile lifecycle."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from support import t
import terminal_profile as terminal


class TerminalProfileTests(unittest.TestCase):
    def setUp(self):
        self.old = 'old-profile'
        self.new = 'new-profile'
        self.schema = terminal.PROFILE + ':' + terminal.PATH + ':' + self.new + '/'
        self.keys = {'visible-name': 'Ashtadala Night', **terminal.terminal_colors()}
        self.values = {(terminal.LIST, 'list'): repr([self.old]),
                       (terminal.LIST, 'default'): repr(self.old)}
        self.values[(terminal.PROFILE + ':' + terminal.PATH + ':' + self.old + '/', 'visible-name')] = "'Existing'"
        self.writes = []
        self.commands = []
        for target, replacement in (
            ('os.geteuid', lambda: 1000), ('shutil.which', lambda _: '/usr/bin/dconf'),
            ('gschema_exists', lambda _: True), ('uuid.uuid4', lambda: self.new),
            ('gget', lambda s, k: self.values[s, k]), ('gset', self.write), ('run', self.run_command),
        ):
            patcher = patch('terminal_profile.' + target, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = patch.dict('os.environ', {'DBUS_SESSION_BUS_ADDRESS': 'test'})
        env.start()
        self.addCleanup(env.stop)

    def write(self, schema, key, value):
        self.writes.append((schema, key, value))
        self.values[schema, key] = value

    def run_command(self, command, **kwargs):
        self.commands.append(command)
        return SimpleNamespace(stdout='\n'.join(self.keys).encode(), returncode=0)

    def test_create_preserves_default_and_existing(self):
        before = self.values.copy()
        terminal.create_profile()
        self.assertEqual(self.values[terminal.LIST, 'list'], repr([self.old, self.new]))
        for k, v in before.items():
            if k != (terminal.LIST, 'list'):
                self.assertEqual(self.values[k], v)
        self.assertEqual({k for s, k, _ in self.writes if s == self.schema}, set(self.keys))

    def test_duplicate_does_not_write(self):
        self.values[(terminal.PROFILE + ':' + terminal.PATH + ':' + self.old + '/', 'visible-name')] = "'Ashtadala Night'"
        with self.assertRaises(t.ThemeError):
            terminal.create_profile()
        self.assertFalse(self.writes)

    def test_missing_key_does_not_write(self):
        del self.keys['palette']
        with self.assertRaises(t.ThemeError):
            terminal.create_profile()
        self.assertFalse(self.writes)

    def test_failed_write_resets_only_new_profile(self):
        def fail(schema, key, value):
            if key == 'palette':
                raise t.ThemeError('write failed')
            self.write(schema, key, value)
        with patch('terminal_profile.gset', fail), self.assertRaises(t.ThemeError):
            terminal.create_profile()
        self.assertEqual(self.values[terminal.LIST, 'list'], repr([self.old]))
        self.assertEqual(self.commands[-1], ['dconf', 'reset', '-f', terminal.PATH + ':' + self.new + '/'])

    def test_concurrent_list_change_is_not_overwritten(self):
        def concurrent(schema, key, value):
            self.write(schema, key, value)
            self.values[terminal.LIST, 'list'] = repr([self.old, 'external'])
        with patch('terminal_profile.gset', concurrent), self.assertRaises(t.ThemeError):
            terminal.create_profile()
        self.assertEqual(self.values[terminal.LIST, 'list'], repr([self.old, 'external']))
        self.assertEqual(self.commands[-1], ['dconf', 'reset', '-f', terminal.PATH + ':' + self.new + '/'])

    def test_terminal_ansi(self):
        p = terminal.terminal_colors()
        colors = p['palette']
        self.assertEqual(len(set(colors)), 16)
        self.assertEqual(colors[0], p['background-color'])
        self.assertEqual(colors[1:7], [t.ACCENTS[r] for r in ('red', 'green', 'yellow', 'blue', 'purple', 'cyan')])
        for color in colors[1:]:
            self.assertGreaterEqual(t.contrast(color, p['background-color']), 4.5)
        for i in range(8):
            self.assertGreater(t.relative_luminance(colors[i+8]), t.relative_luminance(colors[i]))
        for name in ('highlight', 'cursor'):
            self.assertGreaterEqual(t.contrast(p[name+'-foreground-color'], p[name+'-background-color']), 4.5)
