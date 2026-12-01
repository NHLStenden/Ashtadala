"""Regression checks for the legacy controls and Shell state overrides."""
import unittest
from test_refinement import declarations, t


class OtherToolkitTests(unittest.TestCase):
    def test_neutral_and_destructive_button_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        ordinary = ('button.text-button:not(.flat):not(.link):not(.suggested-action)'
                    ':not(.default):not(.destructive-action):not(.titlebutton):not(.osd)'
                    ':not(.color):not(.font):not(.combo):not(.popup):not(:disabled)')
        for state, alpha in (('', '0.10'), (':hover', '0.15'), (':active', '0.30'),
                             (':checked', '0.30'), (':checked:hover', '0.35'),
                             (':checked:active', '0.40')):
            self.assertIn(f'background-color: alpha(currentColor, {alpha});',
                          '\n'.join(declarations(css, ordinary + state)))
        for state, alpha in (('', '0.15'), (':hover', '0.20'), (':active', '0.35'),
                             (':checked', '0.35'), (':checked:hover', '0.40'),
                             (':checked:active', '0.45')):
            selector = 'button.destructive-action:not(.osd):not(:disabled)' + state
            self.assertIn(f'background-color: alpha({v["ERROR"]}, {alpha});',
                          '\n'.join(declarations(css, selector)))
        self.assertIn('background-image: none;', '\n'.join(declarations(css, ordinary)))
        self.assertIn('background-color: transparent;', '\n'.join(declarations(
            css, 'button.destructive-action.flat:not(.osd):not(:disabled)')))

    def test_geometry_does_not_depend_on_sensitivity(self):
        css = t.expand('gtk3.css', t.tokens(t.ACCENTS['peach']))
        for selector, props in (
            ('switch', ('padding: 2px;',)),
            ('switch slider', ('min-width: 18px;', 'min-height: 18px;', 'margin: 0;')),
            ('checkbutton:not(.selection-mode) check', ('min-width: 18px;', 'min-height: 18px;', 'border-radius: 6px;')),
            ('levelbar.horizontal block', ('min-height: 8px;',)),
            ('levelbar.vertical block', ('min-width: 8px;',)),
            ('scale.horizontal:not(.color):not(.fine-tune):not(.marks-before):not(.marks-after) slider',
             ('min-width: 22px;', 'min-height: 16px;', 'margin: -7px 0;', 'border-radius: 99px;')),
            ('scale.vertical:not(.color):not(.fine-tune):not(.marks-before):not(.marks-after) slider',
             ('min-width: 16px;', 'min-height: 22px;', 'margin: 0 -7px;', 'border-radius: 99px;')),
        ):
            body = '\n'.join(declarations(css, selector))
            for prop in props:
                self.assertIn(prop, body, selector)

    def test_disabled_controls_keep_semantic_colors(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            css = t.expand('gtk3.css', v)
            for selector, role in (
                ('switch:checked:disabled', 'ACCENT'),
                ('switch:not(:checked):disabled', 'MENU_HOVER'),
                ('checkbutton check:checked:disabled', 'ACCENT'),
                ('radiobutton radio:checked:disabled', 'ACCENT'),
                ('levelbar:disabled block:not(.empty)', 'ACCENT'),
                ('levelbar:disabled block.low', 'WARNING'),
                ('levelbar:disabled block.full', 'SUCCESS'),
                ('scale:not(.color):disabled trough', 'TRACK'),
                ('scale:not(.color):disabled highlight', 'LEVEL'),
                ('progressbar:not(.osd):disabled trough', 'BORDER'),
                ('progressbar:not(.osd):disabled trough:not(.empty) progress', 'LEVEL'),
            ):
                self.assertIn(f'background-color: alpha({v[role]}, 0.50);',
                              '\n'.join(declarations(css, selector)), selector)

    def test_shell_default_buttons_and_indicators(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            css = t.expand('shell-extra.css', v)
            for state, role in (('', 'ACCENT'), (':hover', 'ACCENT_HOVER'), (':active', 'ACCENT_ACTIVE')):
                for selector in ('.button.default' + state, '.check-box:checked' + state + ' StIcon'):
                    body = '\n'.join(declarations(css, selector))
                    self.assertIn(f'background-color: {v[role]};', body)
                    self.assertIn(f'color: {v[role + "_FG"]};', body)
            self.assertIn(f'background-color: {v["SURFACE"]};',
                          '\n'.join(declarations(css, '.popup-sub-menu')))

    def test_legacy_cell_selection_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('treeview.view', 'iconview.view'):
            for state, role in (('hover', 'ITEM_SELECTION_HOVER'), ('active', 'ITEM_SELECTION_ACTIVE')):
                selector = node + ':selected:not(:disabled):not(:drop(active)):not(:backdrop):' + state
                self.assertIn(f'background-color: {v[role]};', '\n'.join(declarations(css, selector)))
