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
        self.assertIn(f'border-color: {v["DEEP"]};',
                      '\n'.join(declarations(css, 'scale:not(.color):not(:disabled):not(.marks-before):not(.marks-after) slider')))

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
                (t.expand('gtk3.css', v), '.navigation-sidebar > row:selected:not(:disabled):not(:backdrop):not(:drop(active))'),
                (t.gtk4_override(accent), '.navigation-sidebar > row:selected:not(:disabled):not(:drop(active))'),
            ):
                for state, color in zip(('hover', 'active'), shades[1:]):
                    selector = prefix + ':' + state
                    if css.startswith('/* Ashtadala */'):
                        selector += ':not(:backdrop)'
                    self.assertIn(f'background-color: {color};', '\n'.join(declarations(css, selector)))

    def test_sidebar_selection_does_not_override_drop_feedback(self):
        css = re.sub(r'/\*.*?\*/', '', t.gtk4_override(t.ACCENTS['peach']), flags=re.S)
        for node in ('row', 'child', 'flowboxchild'):
            prefix = f'.navigation-sidebar > {node}:selected'
            selectors = [selector.strip() for head in re.findall(r'([^{}]+)\{[^{}]*\}', css)
                         for selector in head.split(',') if selector.strip().startswith(prefix)]
            self.assertGreaterEqual(len(selectors), 15)
            for selector in selectors:
                self.assertIn(':not(:disabled)', selector)
                self.assertIn(':not(:drop(active))', selector)
            self.assertTrue(declarations(css, prefix + ':not(:disabled):not(:drop(active))'))
            self.assertTrue(declarations(css, f'{node}:focus:focus-visible:not(:disabled):not(:backdrop):not(:drop(active))'))

    def test_inactive_navigation_and_content_selection(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertGreaterEqual(t.contrast(v['SELECTION'], v['SURFACE']), 4.5)
            gtk3 = t.expand('gtk3.css', v)
            gtk4 = t.gtk4_override(accent)
            for css, prefixes, ink in (
                (gtk3, ('placessidebar.sidebar row', '.navigation-sidebar > row',
                        'stacksidebar list > row'), '@theme_text_color'),
                (gtk4, ('.navigation-sidebar > row', 'stacksidebar list:not(.navigation-sidebar) > row',
                        '.navigation-sidebar > child', '.navigation-sidebar > flowboxchild'),
                 'var(--view-fg-color, #ffffff)'),
                (t.gtk4_theme(accent), ('.navigation-sidebar > row',
                        'stacksidebar list:not(.navigation-sidebar) > row',
                        '.navigation-sidebar > child', '.navigation-sidebar > flowboxchild'),
                 'var(--view-fg-color, #ffffff)'),
            ):
                for prefix in prefixes:
                    selector = prefix + ':selected:not(:disabled):not(:drop(active))'
                    active = '\n'.join(declarations(css, selector))
                    self.assertIn(f'background-color: {v["SELECTION"]};', active)
                    self.assertIn(f'color: {v["SELECTION_FG"]};', active)
                    self.assertIn('background-image: none;', active)
                    inactive = selector + ':backdrop'
                    body = '\n'.join(declarations(css, inactive))
                    self.assertIn(f'color: {ink};', body)
                    if prefix.endswith('row'):
                        self.assertIn('background-color: transparent;', body)
                        self.assertIn('background-image: ' + t.item_selection_image(
                            v['SURFACE'], v['SELECTION']) + ';', body)
                        self.assertIn('box-shadow: none;', body)
                        self.assertIn('background-size: 3px 60%, 3px 3px, 3px 3px,', body)
                        self.assertIn('8px center, 8px top, 8px bottom;', body)
                        self.assertIn('border-radius: 6px;', body)
                        self.assertIn('calc(100% - 1px) 50%',
                                      '\n'.join(declarations(css, inactive + ':dir(rtl)')))
                    else:
                        self.assertIn(f'background-color: {v["SURFACE"]};', body)
                        self.assertIn(f'box-shadow: inset 0 0 0 2px {v["SELECTION"]};', body)
                    for child in ('label:not(:disabled)', 'image:not(:disabled)'):
                        self.assertIn(f'color: {ink};',
                                      '\n'.join(declarations(css, inactive + ' ' + child)))
                    for child in ('label link:not(:disabled)', 'button.link:not(:disabled)',
                                  'button.link:not(:disabled) > label'):
                        self.assertIn(f'color: {v["LINK"]};',
                                      '\n'.join(declarations(css, inactive + ' ' + child)))
            for css, selector in ((gtk3, 'treeview.view:selected'),
                                  (gtk3, 'entry:not(:disabled) selection'),
                                  (gtk4, 'entry:not(:disabled) text selection')):
                role = 'ITEM_SELECTION' if selector == 'treeview.view:selected' else 'SELECTION'
                self.assertIn(f'background-color: {v[role]};',
                              '\n'.join(declarations(css, selector)))

    def test_quick_settings_geometry_and_weight(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('shell-extra.css', v)
        for selector, radius in (
            ('.quick-toggle', '14px'), ('.quick-toggle-has-menu', '14px'),
            ('.quick-toggle-has-menu .quick-toggle:ltr', '14px 0 0 14px'),
            ('.quick-toggle-has-menu .quick-toggle:rtl', '0 14px 14px 0'),
            ('.quick-toggle-has-menu .quick-toggle:ltr:last-child', '14px'),
            ('.quick-toggle-has-menu .quick-toggle:rtl:last-child', '14px'),
            ('.quick-toggle-has-menu .quick-toggle-menu-button:ltr', '0 14px 14px 0'),
            ('.quick-toggle-has-menu .quick-toggle-menu-button:rtl', '14px 0 0 14px'),
        ):
            self.assertIn(f'border-radius: {radius};', '\n'.join(
                declarations(css, '.quick-settings ' + selector)))
        track = '\n'.join(declarations(css, '.quick-settings .slider'))
        self.assertIn('-barlevel-height: 4px;', track)
        self.assertIn('-slider-handle-radius: 10px;', track)
        self.assertIn(f'-barlevel-background-color: {v["TRACK"]};', track)
        self.assertIn(f'-barlevel-active-background-color: {v["LEVEL"]};', track)
        self.assertGreaterEqual(t.contrast(v['TRACK'], v['POPUP']), 3)

    def test_control_details_are_scoped(self):
        v = t.tokens(t.ACCENTS['peach'])
        for css, separator, prefix, suffix in (
            (t.expand('gtk3.css', v), ' ', 'button.titlebutton.', ''),
            (t.gtk4_override(v['ACCENT']), ' > ', 'windowcontrols > button.', ' > image'),
            (t.gtk4_theme(v['ACCENT']), ' > ', 'windowcontrols > button.', ' > image'),
        ):
            for role in ('minimize', 'maximize', 'close'):
                selector = prefix + role + ':not(:disabled)'
                if role != 'close':
                    selector += ':not(:backdrop)'
                selector += ':not(:hover):not(:active):not(:focus)' + suffix
                self.assertIn(f'box-shadow: inset 0 0 0 1px {v["EDGE_POPUP"]};',
                              '\n'.join(declarations(css, selector)))
            for direction, dimension in (('horizontal', 'height'), ('vertical', 'width')):
                selector = (f'progressbar.{direction}:not(.osd):not(:disabled)'
                            + separator + 'trough')
                if css == t.gtk4_override(v['ACCENT']):
                    self.assertFalse(declarations(css, selector))
                else:
                    self.assertIn(f'min-{dimension}: 6px;',
                                  '\n'.join(declarations(css, selector)))
        gtk4 = t.gtk4_override(v['ACCENT'])
        self.assertIn(f'linear-gradient(to top, {v["TAB"]} 4px, transparent 4px)', gtk4)
        self.assertIn(f'background-color: {v["TRACK"]};', '\n'.join(declarations(
            gtk4, 'scale:not(.color):not(:disabled) > trough')))

    def test_content_selection_in_both_gtk4_layers(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            for css in (t.gtk4_override(accent), t.gtk4_theme(accent)):
                for node in ('listview:not(.navigation-sidebar) > row',
                             'gridview:not(.navigation-sidebar) > child',
                             'list:not(.navigation-sidebar) > row',
                             'flowbox:not(.navigation-sidebar) > flowboxchild',
                             'treeview.view', 'iconview.view'):
                    selector = node + ':selected:not(:disabled):not(:drop(active))'
                    body = '\n'.join(declarations(css, selector))
                    if node.endswith(' > row'):
                        self.assertIn(f'background-image: {t.item_selection_image(v["ITEM_SELECTION"], v["SELECTION"])};', body)
                    else:
                        self.assertIn(f'background-color: {v["ITEM_SELECTION"]};', body)
                    ink = v['SELECTION'] if node in ('treeview.view', 'iconview.view') else 'var(--view-fg-color, #ffffff)'
                    self.assertIn(f'color: {ink};', body)
                    focus = selector + ':focus:focus-visible:not(:backdrop)'
                    self.assertIn(f'outline-color: {v["FOCUS"]};',
                                  '\n'.join(declarations(css, focus)))
                for node in ('row', 'child', 'flowboxchild'):
                    selector = f'.navigation-sidebar > {node}:selected:not(:disabled):not(:drop(active)):backdrop button.link:not(:disabled) > label'
                    self.assertIn(f'color: {v["LINK"]};',
                                  '\n'.join(declarations(css, selector)))

    def test_generic_gtk3_navigation_matches_gtk4(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        gtk4 = t.gtk4_override(v['ACCENT'])
        prefix = '.navigation-sidebar > row:selected:not(:disabled):not(:drop(active))'
        for state in ('', ':backdrop', ':backdrop:dir(rtl)', ':backdrop label:not(:disabled)',
                      ':backdrop image:not(:disabled)', ':backdrop button.link:not(:disabled) > label'):
            def normalized(css):
                bodies = declarations(css, prefix + state)
                self.assertTrue(bodies)
                return sorted(line.strip().replace('@theme_text_color', '#ffffff').replace(
                    'var(--view-fg-color, #ffffff)', '#ffffff')
                    for body in bodies for line in body.splitlines() if line.strip())
            self.assertEqual(normalized(gtk3), normalized(gtk4))

    def test_switch_states_share_ink_and_fill(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            for css, join in ((t.expand('gtk3.css', v), ' '),
                              (t.gtk4_override(accent), ' > '),
                              (t.gtk4_theme(accent), ' > ')):
                checked = 'switch:checked:not(:disabled)'
                for state, role in (('', 'ACCENT'), (':hover', 'ACCENT_HOVER'),
                                    (':active', 'ACCENT_ACTIVE')):
                    body = '\n'.join(declarations(css, checked + state))
                    self.assertIn(f'background-color: {v[role]};', body)
                    self.assertIn(f'border-color: {v[role]};', body)
                    self.assertGreaterEqual(t.contrast(v[role], v['ACCENT_FG']), 4.5)
                self.assertIn(f'background-color: {v["SWITCH_HANDLE"]};',
                              '\n'.join(declarations(css, checked + join + 'slider')))
                for state, role in (('', 'MENU_HOVER'), (':hover', 'BORDER'), (':active', 'HOVER')):
                    self.assertIn(f'background-color: {v[role]};', '\n'.join(
                        declarations(css, 'switch:not(:checked):not(:disabled)' + state)))
                    self.assertGreaterEqual(t.contrast(v[role], v['SWITCH_HANDLE']), 3)
                self.assertIn(f'background-color: {v["SWITCH_HANDLE"]};', '\n'.join(
                    declarations(css, 'switch:not(:disabled)' + join + 'slider')))

    def test_track_geometry_excludes_special_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        stock = t.gtk4_theme(v['ACCENT'])
        overlay = t.gtk4_override(v['ACCENT'])
        for direction, dimension in (('horizontal', 'height'), ('vertical', 'width')):
            selector = f'scale.{direction}:not(.color):not(:disabled):not(.fine-tune):not(.marks-before):not(.marks-after)'
            for css, join in ((gtk3, ' '), (stock, ' > ')):
                self.assertIn(f'min-{dimension}: 2px;', '\n'.join(declarations(css, selector + join + 'trough')))
            self.assertFalse(declarations(overlay, selector + ' > trough'))
            for css, join in ((gtk3, ' '), (stock, ' > '), (overlay, ' > ')):
                prefix = f'progressbar.{direction}:not(.osd):not(:disabled)' + join + 'trough'
                if css == overlay:
                    self.assertFalse(declarations(css, prefix + ':not(.empty)' + join + 'progress'))
                else:
                    self.assertIn(f'min-{dimension}: 6px;', '\n'.join(declarations(css, prefix + ':not(.empty)' + join + 'progress')))
                self.assertFalse(declarations(css, prefix + join + 'progress'))
                self.assertIn(f'background-color: {v["BORDER"]};', '\n'.join(declarations(css, 'progressbar:not(.osd):not(:disabled)' + join + 'trough')))
        self.assertGreaterEqual(t.contrast(v['BORDER'], v['PROGRESS']), 3)

    def test_shell_close_edge_preserves_native_shadow(self):
        v = t.tokens(t.ACCENTS['peach'])
        shell = t.expand('shell-extra.css', v)
        self.assertIn(f'border-color: {v["EDGE_POPUP"]};', '\n'.join(declarations(shell, '.window-close')))
        for state in ('', ':hover', ':active', ':focus'):
            body = '\n'.join(declarations(shell, '.window-close' + state))
            self.assertNotIn('box-shadow:', body)
            self.assertNotIn('border-width:', body)
            if state:
                self.assertIn('border-color: transparent;', body)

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
