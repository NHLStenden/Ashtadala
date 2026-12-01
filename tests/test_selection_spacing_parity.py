"""Selection clearance, navigation roles and Shell slider coverage."""
import unittest
from test_refinement import declarations, t
from test_theme import SHELL_SOURCE


class SelectionSpacingParityTests(unittest.TestCase):
    def test_gtk3_leading_clearance_is_state_independent(self):
        css = t.expand('gtk3.css', t.tokens(t.ACCENTS['peach']))
        for direction, side in (('ltr', 'left'), ('rtl', 'right')):
            selector = f'list:not(.navigation-sidebar) > row:dir({direction})'
            self.assertIn(f'padding-{side}: 16px;', '\n'.join(declarations(css, selector)))
            self.assertFalse(declarations(css, selector + ':selected'))
            for node, padding in (('placessidebar list:not(.navigation-sidebar) > row', 0),
                                  ('placessidebar list:not(.navigation-sidebar) > row.sidebar-placeholder-row', 8),
                                  ('stacksidebar list:not(.navigation-sidebar) > row', 4)):
                self.assertIn(f'padding-{side}: {padding}' + ('px;' if padding else ';'),
                              '\n'.join(declarations(css, node + f':dir({direction})')))

    def test_navigation_marker_clearance_is_state_independent(self):
        accent = t.ACCENTS['peach']
        guard = ':not(.sidebar-placeholder-row):not(.sidebar-new-bookmark-row):not(.separator)'
        for css, stack in ((t.expand('gtk3.css', t.tokens(accent)),
                            'stacksidebar list:not(.navigation-sidebar) > row'),
                           (t.gtk4_override(accent), 'stacksidebar list:not(.navigation-sidebar) > row'),
                           (t.gtk4_theme(accent), 'stacksidebar list:not(.navigation-sidebar) > row')):
            for direction, side in (('ltr', 'left'), ('rtl', 'right')):
                for node, padding in (('.navigation-sidebar > row', '16px'),
                                      (stack, '10px'),
                                      ('placessidebar .navigation-sidebar > row', '0')):
                    selector = node + guard + f':dir({direction})'
                    body = '\n'.join(declarations(css, selector))
                    self.assertIn(f'padding-{side}: {padding};', body)
                    self.assertNotIn('height:', body)
                    self.assertFalse(declarations(css, selector + ':selected'))
                    self.assertFalse(declarations(css, selector + ':backdrop'))

    def test_stacksidebar_matches_navigation_selection(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for suffix in (':selected:not(:disabled):not(:drop(active))',
                       ':selected:not(:disabled):not(:backdrop):not(:drop(active)):hover',
                       ':selected:not(:disabled):not(:backdrop):not(:drop(active)):active',
                       ':selected:not(:disabled):not(:drop(active)):backdrop',
                       ':selected:not(:disabled):not(:drop(active)):backdrop:dir(rtl)',
                       ':selected:focus:not(:disabled):not(:backdrop):not(:drop(active))'):
            native = declarations(css, '.navigation-sidebar > row' + suffix)
            self.assertTrue(native)
            self.assertEqual(native, declarations(css, 'stacksidebar list > row' + suffix))

    def test_shell_sliders_share_levels_outside_quick_settings(self):
        for accent in (*t.ACCENTS.values(), '#222226'):
            v = t.tokens(accent)
            css = t.expand('shell-extra.css', v)
            body = declarations(css, '.slider')
            self.assertEqual(body, declarations(css, '.quick-settings .slider'))
            self.assertIn(f'-barlevel-active-background-color: {v["LEVEL"]};', '\n'.join(body))
            self.assertIn('-barlevel-height: 4px;', '\n'.join(body))

    def test_shell_custom_accent_is_not_recolored_as_stock_surface(self):
        source = SHELL_SOURCE + '\n.test-custom-accent { background-color: -st-accent-color; border-color: #222226; }'
        for accent in t.STOCK_DARK:
            css, _ = t.shell_recolor(source, accent)
            body = '\n'.join(declarations(css, '.test-custom-accent'))
            self.assertIn(f'background-color: {accent};', body)
            self.assertIn(f'border-color: {t.PALETTE["BG"]};', body)
