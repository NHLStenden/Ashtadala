"""Check shared roles on the nodes that actually paint each control."""
import unittest
from test_refinement import declarations, t
from test_theme import SHELL_SOURCE


class CrossToolkitTests(unittest.TestCase):
    def test_check_and_radio_fill_not_covered_by_stock_gradient(self):
        for accent in (*t.ACCENTS.values(), '#777777', '#000000', '#ffffff'):
            v = t.tokens(accent)
            gtk3 = t.expand('gtk3.css', v)
            gtk4 = t.gtk4_override(accent)
            for css, nodes in ((gtk3, ('checkbutton check', 'radiobutton radio')),
                               (gtk4, ('checkbutton > check', 'checkbutton > radio')),
                               (t.gtk4_theme(accent), ('checkbutton > check', 'checkbutton > radio'))):
                for node in nodes:
                    for checked in ('checked', 'indeterminate'):
                        selector = f'{node}:{checked}:not(:disabled)'
                        normal = '\n'.join(declarations(css, selector))
                        self.assertIn('background-image: none;', normal)
                        self.assertIn(f'color: {v["ACCENT_FG"]};', normal)
                        for state, role in (('', 'ACCENT'), (':hover', 'ACCENT_HOVER'), (':active', 'ACCENT_ACTIVE')):
                            body = '\n'.join(declarations(css, selector + state))
                            self.assertIn(f'background-color: {v[role]};', body)
                            self.assertIn(f'border-color: {v[role]};', body)
                # No broad override of the native transparent menu check marks.
                self.assertFalse(declarations(css, 'check:checked:not(:disabled)'))

    def test_shell_switches_match_gtk_states(self):
        for accent in (*t.ACCENTS.values(), '#777777', '#000000', '#ffffff'):
            v = t.tokens(accent)
            shell = t.expand('shell-extra.css', v)
            for selector, role in (('.toggle-switch', 'MENU_HOVER'),
                                   ('.toggle-switch:hover', 'BORDER'),
                                   ('.toggle-switch:active', 'HOVER'),
                                   ('.toggle-switch .handle', 'SWITCH_HANDLE'),
                                   ('.toggle-switch:checked .handle', 'SWITCH_HANDLE'),
                                   ('.toggle-switch:checked', 'ACCENT'),
                                   ('.toggle-switch:checked:hover', 'ACCENT_HOVER'),
                                   ('.toggle-switch:checked:active', 'ACCENT_ACTIVE')):
                self.assertIn(f'background-color: {v[role]};', '\n'.join(declarations(shell, selector)))

    def test_text_selection_role_in_all_layers(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff'):
            v = t.tokens(accent)
            for css, selector in ((t.expand('gtk3.css', v), 'entry:not(:disabled) selection'),
                                  (t.gtk4_override(accent), 'text:not(:disabled) > selection'),
                                  (t.gtk4_theme(accent), 'editablelabel:not(:disabled) text selection')):
                body = '\n'.join(declarations(css, selector))
                self.assertIn(f'background-color: {v["SELECTION"]};', body)
                self.assertIn(f'color: {v["SELECTION_FG"]};', body)
            shell = '\n'.join(declarations(t.expand('shell-extra.css', v), 'StEntry'))
            self.assertIn(f'selection-background-color: {v["SELECTION"]};', shell)
            self.assertIn(f'selected-color: {v["SELECTION_FG"]};', shell)
            stock = t.gtk4_theme(accent)
            for prefix in ('theme_selected', 'theme_unfocused_selected'):
                self.assertIn(f'@define-color {prefix}_bg_color {v["SELECTION"]};', stock)
                self.assertIn(f'@define-color {prefix}_fg_color {v["SELECTION_FG"]};', stock)

    def test_level_fill_and_border_in_all_layers(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        for css, selector in ((gtk3, 'scale:not(.color):not(:disabled) highlight'),
                              (gtk3, 'progressbar:not(:disabled) trough:not(.empty) progress'),
                              (t.gtk4_override(v['ACCENT']), 'scale:not(.color):not(:disabled) > trough > highlight'),
                              (t.gtk4_override(v['ACCENT']), 'progressbar:not(:disabled) > trough:not(.empty) > progress'),
                              (t.gtk4_theme(v['ACCENT']), 'scale:not(.color):not(:disabled) > trough > highlight'),
                              (t.gtk4_theme(v['ACCENT']), 'progressbar:not(:disabled) > trough:not(.empty) > progress')):
            body = '\n'.join(declarations(css, selector))
            self.assertIn('background-image: none;', body)
            self.assertIn(f'background-color: {v["LEVEL"]};', body)
            self.assertIn(f'border-color: {v["LEVEL"]};', body)
        shell = t.expand('shell-extra.css', v)
        for selector in ('.quick-settings .slider', '.osd-window .level'):
            body = '\n'.join(declarations(shell, selector))
            self.assertIn(f'-barlevel-active-background-color: {v["LEVEL"]};', body)
            self.assertIn(f'-barlevel-background-color: {v["TRACK"]};', body)
            self.assertIn(f'-barlevel-overdrive-color: {v["ERROR"]};', body)

    def test_shell_entry_selection_keeps_original_specificity(self):
        source = SHELL_SOURCE + '\n.search-entry, .login-dialog-prompt-entry, StEntry { selection-background-color: st-transparentize(-st-accent-color, 0.7); selected-color: #eeeeec; background-color: #222226; }\n.other { selected-color: #eeeeec; }'
        css, counts = t.shell_recolor(source, '#fb996c')
        self.assertEqual(counts['text_selection'], 1)
        for selector in ('.search-entry', '.login-dialog-prompt-entry'):
            body = '\n'.join(declarations(css, selector))
            self.assertIn('selection-background-color: #ee8dac;', body)
            self.assertIn('selected-color: #13161e;', body)
            self.assertIn('background-color: #181c29;', body)
        self.assertIn('selected-color: #eeeeec;', '\n'.join(declarations(css, '.other')))
