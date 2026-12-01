"""Regression checks for shared switch and level control roles."""
import unittest
from test_refinement import declarations, t


class ControlContractTests(unittest.TestCase):
    def test_white_switch_handles_independent_of_accent(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertEqual(v['SWITCH_HANDLE'], '#ffffff')
            for css, child in ((t.expand('gtk3.css', v), ' slider'),
                               (t.gtk4_override(accent), ' > slider'),
                               (t.gtk4_theme(accent), ' > slider')):
                for prefix in ('switch:not(:disabled)', 'switch:checked:not(:disabled)'):
                    body = '\n'.join(declarations(css, prefix + child))
                    self.assertIn('background-color: #ffffff;', body)
                    if prefix == 'switch:not(:disabled)':
                        self.assertIn('background-image: none;', body)
            shell = t.expand('shell-extra.css', v)
            for selector in ('.toggle-switch .handle', '.toggle-switch:checked .handle'):
                self.assertIn('background-color: #ffffff;', '\n'.join(declarations(shell, selector)))

    def test_standard_track_and_progress_geometry(self):
        accent = t.ACCENTS['peach']
        for css, child in ((t.expand('gtk3.css', t.tokens(accent)), ' '),
                           (t.gtk4_theme(accent), ' > ')):
            for orientation, size in (('horizontal', 'height'), ('vertical', 'width')):
                for state in (':not(:disabled)', ':disabled'):
                    selector = (f'scale.{orientation}:not(.color){state}'
                                ':not(.fine-tune):not(.marks-before):not(.marks-after)' + child + 'trough')
                    self.assertIn(f'min-{size}: 2px;', '\n'.join(declarations(css, selector)))
                    selector = f'progressbar.{orientation}:not(.osd){state}' + child + 'trough'
                    self.assertIn(f'min-{size}: 6px;', '\n'.join(declarations(css, selector)))
        shell = t.expand('shell-extra.css', t.tokens(accent))
        for selector in ('.slider', '.quick-settings .slider', '.osd-window .level'):
            self.assertIn('-barlevel-height: 4px;', '\n'.join(declarations(shell, selector)))

    def test_level_roles_are_not_primary_accent(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff'):
            v = t.tokens(accent)
            for css, node in ((t.expand('gtk3.css', v), 'levelbar:not(:disabled) block'),
                              (t.gtk4_override(accent), 'levelbar > trough > block'),
                              (t.gtk4_theme(accent), 'levelbar > trough > block')):
                for suffix, role in (('.low', 'WARNING'), ('.full', 'SUCCESS')):
                    self.assertIn(f'background-color: {v[role]};', '\n'.join(declarations(css, node + suffix)))
                normal = ':not(.empty)' if 'not(:disabled)' in node else ':not(.empty):not(.low):not(.full)'
                self.assertIn(f'background-color: {v["LEVEL"]};', '\n'.join(declarations(css, node + normal)))
            for css in (t.expand('gtk3.css', v), t.gtk4_theme(accent)):
                self.assertIn(f'background-color: {v["PROGRESS"]};', '\n'.join(declarations(css, 'treeview.view.progressbar:selected:not(:disabled)')))
