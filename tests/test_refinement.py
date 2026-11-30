import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import ashtadala as t
import terminal_profile as terminal


def declarations(css, selector):
    """Return declarations for an exact selector, independent of comments."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    return [body for head, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
            if selector in (s.strip() for s in head.split(','))]


class RefinementTests(unittest.TestCase):
    def test_material_hierarchy(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertLess(t.relative_luminance(v['PANEL']), t.relative_luminance(v['POPUP']))
            self.assertLess(t.relative_luminance(v['POPUP']), t.relative_luminance(v['SURFACE']))
            self.assertLess(t.contrast(v['PANEL'], v['POPUP']), 1.10)
            for k in ('BG', 'PANEL', 'SURFACE', 'POPUP'):
                for fg in ('#ffffff', v['LINK'], v['FOCUS'], v['SUCCESS'], v['ERROR']):
                    self.assertGreaterEqual(t.contrast(v[k], fg), 4.5)

    def test_popup_consistency(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        gtk4 = t.gtk4_override(v['ACCENT'])
        shell = t.expand('shell-extra.css', v)
        for css, selector, prop in (
            (gtk3, 'popover.background:not(.osd):not(.touch-selection):not(.magnifier)', 'background-color'),
            (gtk4, 'popover:not(.osd):not(.touch-selection):not(.magnifier)', '--popover-bg-color'),
            (shell, '.popup-menu-content', 'background-color'),
        ):
            self.assertIn(f'{prop}: {v["POPUP"]};', '\n'.join(declarations(css, selector)))
        self.assertNotIn('box-shadow:', '\n'.join(declarations(shell, '.popup-menu-content')))
        self.assertIn('@media (prefers-contrast: no-preference)', gtk4)

    def test_gtk4_outline_scope_and_stock_popup(self):
        accent = t.ACCENTS['peach']
        css = t.gtk4_override(accent)
        selector = ('window.csd:not(.solid-csd):not(.ssd):not(.ssd-frame)'
                    ':not(.maximized):not(.fullscreen):not(.tiled):not(.tiled-top)'
                    ':not(.tiled-bottom):not(.tiled-left):not(.tiled-right)')
        for suffix, token in (('', 'EDGE_ACTIVE'), (':backdrop', 'EDGE_INACTIVE')):
            self.assertIn(f'outline-color: {t.tokens(accent)[token]};',
                          '\n'.join(declarations(css, selector + suffix)))
        stock = t.gtk4_theme(accent)
        for node in ('contents', 'arrow'):
            selector = f'popover.menu:not(.osd):not(.touch-selection):not(.magnifier) > {node}'
            self.assertIn(f'background-color: {t.tokens(accent)["POPUP"]};',
                          '\n'.join(declarations(stock, selector)))

    def test_slider_edge_contrast(self):
        v = t.tokens(t.ACCENTS['peach'])
        for adjacent in ('TRACK', 'LEVEL', 'CONTROL_NEUTRAL'):
            self.assertGreaterEqual(t.contrast(v['DEEP'], v[adjacent]), 3)
        self.assertGreaterEqual(t.contrast(v['TRACK'], v['SURFACE']), 3)
        css = t.expand('gtk3.css', v)
        self.assertIn(f'box-shadow: inset 0 0 0 1px {v["DEEP"]};',
                      '\n'.join(declarations(css, 'scale:not(.color):not(:disabled) slider')))

    def test_selection_states(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            shades = [v[k] for k in ('SELECTION', 'SELECTION_HOVER', 'SELECTION_ACTIVE')]
            self.assertEqual(shades[0], t.ACCENTS['red'])
            self.assertGreater(t.relative_luminance(shades[0]), t.relative_luminance(shades[1]))
            self.assertGreater(t.relative_luminance(shades[1]), t.relative_luminance(shades[2]))
            for color in shades:
                self.assertGreaterEqual(t.contrast(color, v['SELECTION_FG']), 4.5)
                self.assertGreaterEqual(t.contrast(color, v['MENU_HOVER']), 3)
            for css, prefix in (
                (t.expand('gtk3.css', v), 'row.activatable:selected:not(:disabled):not(:backdrop):not(:drop(active))'),
                (t.gtk4_override(accent), '.navigation-sidebar > row:selected:not(:disabled):not(:drop(active))'),
            ):
                for state, color in zip(('hover', 'active'), shades[1:]):
                    self.assertIn(f'background-color: {color};', '\n'.join(declarations(css, prefix + ':' + state)))

    def test_sidebar_selection_does_not_override_drop_feedback(self):
        css = re.sub(r'/\*.*?\*/', '', t.gtk4_override(t.ACCENTS['peach']), flags=re.S)
        for node in ('row', 'child', 'flowboxchild'):
            prefix = f'.navigation-sidebar > {node}:selected'
            selectors = [selector.strip() for head in re.findall(r'([^{}]+)\{[^{}]*\}', css)
                         for selector in head.split(',') if selector.strip().startswith(prefix)]
            self.assertEqual(len(selectors), 8)
            for selector in selectors:
                self.assertIn(':not(:disabled)', selector)
                self.assertIn(':not(:drop(active))', selector)
            self.assertTrue(declarations(css, prefix + ':not(:disabled):not(:drop(active))'))
            self.assertTrue(declarations(css, f'{node}:focus:focus-visible:not(:disabled):not(:backdrop):not(:drop(active))'))

    def test_menu_targeting(self):
        v = t.tokens(t.ACCENTS['peach'])
        self.assertGreaterEqual(t.contrast(v['MENU_HOVER'], v['POPUP']), 1.3)
        for color in (v['MENU_HOVER'], v['MENU_ACTIVE']):
            self.assertGreaterEqual(t.contrast(color, '#eeeeec'), 4.5)
            self.assertGreaterEqual(t.contrast(color, v['FOCUS']), 3)
        for css, selector in (
            (t.expand('gtk3.css', v), 'menu menuitem:not(:disabled):not(:backdrop):hover'),
            (t.expand('gtk3.css', v), 'modelbutton.flat:not(:disabled):not(:backdrop):selected'),
            (t.gtk4_override(v['ACCENT']), 'popover.menu modelbutton:not(:disabled):selected'),
            (t.expand('shell-extra.css', v), '.popup-menu-item:hover'),
            (t.expand('shell-extra.css', v), '.popup-sub-menu .popup-menu-item:selected'),
        ):
            self.assertIn(f'background-color: {v["MENU_HOVER"]};', '\n'.join(declarations(css, selector)))

    def test_accent_state_contrast(self):
        for r in range(0, 256, 17):
            for g in range(0, 256, 17):
                for b in range(0, 256, 17):
                    v = t.tokens(f'#{r:02x}{g:02x}{b:02x}')
                    for role in ('ACCENT', 'SPLIT'):
                        for state in ('', '_HOVER', '_ACTIVE'):
                            self.assertGreaterEqual(t.contrast(v[role + state], v[role + '_FG']), 4.5)

    def test_shell_checked_states(self):
        for accent in (*t.ACCENTS.values(), '#777777', '#7e69dd', '#000000', '#ffffff'):
            v = t.tokens(accent)
            css = t.expand('shell-extra.css', v)
            for prefix, role in (
                ('.quick-settings .quick-toggle:checked', 'ACCENT'),
                ('.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked', 'SPLIT'),
            ):
                for suffix, state in (('', ''), (':hover', '_HOVER'), (':active', '_ACTIVE')):
                    body = '\n'.join(declarations(css, prefix + suffix))
                    self.assertIn(f'background-color: {v[role + state]};', body)
                    self.assertIn(f'color: {v[role + "_FG"]};', body)
                self.assertIn(f'box-shadow: inset 0 0 0 2px {v[role + "_FG"]} !important;',
                              '\n'.join(declarations(css, prefix + ':focus')))

    def test_dark_normal_contrast_scope(self):
        accent = t.ACCENTS['peach']
        css = t.gtk4_override(accent)
        guard = '@media (prefers-color-scheme: dark) and (prefers-contrast: no-preference) {'
        self.assertIn(guard, css)
        start = css.index(guard) + len(guard)
        depth = 1
        for i, char in enumerate(css[start:], start):
            depth += (char == '{') - (char == '}')
            if depth == 0:
                self.assertFalse(css[i + 1:].strip())
                break
        self.assertEqual(depth, 0)
        self.assertIn(guard, t.gtk4_theme(accent))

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
