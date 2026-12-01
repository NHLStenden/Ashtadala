"""Surface hierarchy and GTK4 theme boundaries."""
import unittest
from support import declarations, t


class SurfaceTests(unittest.TestCase):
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
