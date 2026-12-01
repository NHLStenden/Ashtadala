"""Object selection stays distinct from text selection and navigation."""
import unittest
from test_refinement import declarations, t


class ItemSelectionTests(unittest.TestCase):
    def test_item_surfaces_are_existing_accent_independent_and_readable(self):
        base = t.tokens(t.ACCENTS['peach'])
        roles = ('ITEM_SELECTION_BACKDROP', 'ITEM_SELECTION',
                 'ITEM_SELECTION_HOVER', 'ITEM_SELECTION_ACTIVE')
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertEqual([v[r] for r in roles], [base[r] for r in roles])
            self.assertEqual([v[r] for r in roles],
                             [v[r] for r in ('PANEL', 'SURFACE', 'HOVER', 'MENU_HOVER')])
            luminances = [t.relative_luminance(v[r]) for r in roles]
            self.assertEqual(luminances, sorted(set(luminances)))
            for role in roles:
                for ink in ('SELECTION', 'CONTROL_NEUTRAL', 'FOCUS', 'LINK',
                            'LINK_VISITED', 'LINK_HOVER'):
                    self.assertGreaterEqual(t.contrast(v[role], v[ink]), 4.5)
                self.assertGreaterEqual(t.contrast(v[role], '#ffffff'), 4.5)
            for surface in ('DEEP', 'BG', 'PANEL', 'SURFACE'):
                self.assertGreaterEqual(t.contrast(v[surface], v['SELECTION']), 3)
            self.assertEqual(v['SELECTION'], t.ACCENTS['red'])

    def test_item_selection_states_and_markers(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        for css, rows, tiles in (
            (gtk3, ('row',), ('flowboxchild',)),
            *((css, ('listview:not(.navigation-sidebar) > row',
                      'list:not(.navigation-sidebar) > row'),
                     ('gridview:not(.navigation-sidebar) > child',
                      'flowbox:not(.navigation-sidebar) > flowboxchild'))
              for css in (t.gtk4_override(v['ACCENT']), t.gtk4_theme(v['ACCENT']))),
        ):
            for node in (*rows, *tiles):
                selector = node + ':selected:not(:disabled):not(:drop(active))'
                body = '\n'.join(declarations(css, selector))
                ink = "@theme_text_color" if css is gtk3 else "var(--view-fg-color, #ffffff)"
                self.assertIn(f"color: {ink};", body)
                self.assertNotIn(f'color: {v["SELECTION"]};', body)
                self.assertFalse(declarations(css, selector + " label link:not(:disabled)"))
                for state, role in (('', 'ITEM_SELECTION'),
                                    (':not(:backdrop):hover', 'ITEM_SELECTION_HOVER'),
                                    (':not(:backdrop):active', 'ITEM_SELECTION_ACTIVE'),
                                    (':backdrop', 'ITEM_SELECTION_BACKDROP')):
                    state_body = '\n'.join(declarations(css, selector + state))
                    if node in rows:
                        self.assertIn('background-color: transparent;', state_body)
                        self.assertIn(f'background-image: {t.item_selection_image(v[role], v["SELECTION"])};', state_body)
                        self.assertNotIn(f'background-color: {v[role]};', state_body)
                    else:
                        self.assertIn(f'background-color: {v[role]};', state_body)
                if node in rows:
                    self.assertIn('box-shadow: none;', body)
                    self.assertNotIn('box-shadow: inset', body)
                else:
                    self.assertIn('background-image: none;', body)
                    self.assertIn(f'box-shadow: inset 0 0 0 2px {v["SELECTION"]};', body)
                self.assertIn(f'color: {v["CONTROL_NEUTRAL"]};', '\n'.join(
                    declarations(css, selector + ' label.dim-label:not(:disabled)')))

    def test_list_capsule_geometry_matches_across_toolkits(self):
        accent = t.ACCENTS['peach']
        geometry = None
        for css, rows, tiles in (
            (t.expand('gtk3.css', t.tokens(accent)), ('row',), ('flowboxchild',)),
            *((css, ('listview:not(.navigation-sidebar) > row',
                      'list:not(.navigation-sidebar) > row'),
                     ('gridview:not(.navigation-sidebar) > child',
                      'flowbox:not(.navigation-sidebar) > flowboxchild'))
              for css in (t.gtk4_override(accent), t.gtk4_theme(accent))),
        ):
            for node in rows:
                selector = node + ':selected:not(:disabled):not(:drop(active))'
                body = '\n'.join(declarations(css, selector))
                rtl = '\n'.join(declarations(css, selector + ':dir(rtl)'))
                self.assertIn('background-size: 3px 60%, 3px 3px, 3px 3px,', body)
                self.assertIn('background-position: 1px 50%, 1px 20%, 1px 80%, right center,', body)
                self.assertIn('8px center, 8px top, 8px bottom;', body)
                self.assertIn('background-position: calc(100% - 1px) 50%', rtl)
                self.assertIn('calc(100% - 8px) center, calc(100% - 8px) top, calc(100% - 8px) bottom;', rtl)
                self.assertIn('border-radius: 6px;', body)
                self.assertIn('background-repeat: no-repeat;', body)
                for prop in ('margin', 'padding', 'border-width', 'min-width', 'min-height'):
                    self.assertNotIn(prop + ':', body)
                shape = (body[body.index('  background-size:'):], rtl)
                if geometry is None:
                    geometry = shape
                else:
                    self.assertEqual(shape, geometry)
            for node in tiles:
                selector = node + ':selected:not(:disabled):not(:drop(active))'
                for suffix in ('', ':dir(ltr)', ':dir(rtl)'):
                    body = '\n'.join(declarations(css, selector + suffix))
                    self.assertNotIn('radius:', body)
                    self.assertNotIn('background-size:', body)

    def test_files_capsule_reserves_leading_space_without_column_shift(self):
        accent = t.ACCENTS['peach']
        prefix = '.nautilus-list-view columnview > listview > row'
        for css in (t.gtk4_override(accent), t.gtk4_theme(accent)):
            for direction, side, opposite in (('ltr', 'left', 'right'),
                                               ('rtl', 'right', 'left')):
                body = declarations(css, prefix + f':dir({direction})')
                self.assertEqual(len(body), 1)
                self.assertIn(f'margin-{side}: 16px;', body[0])
                self.assertIn(f'padding-{side}: 8px;', body[0])
                self.assertNotIn(f'margin-{opposite}:', body[0])
                self.assertNotIn(f'padding-{opposite}:', body[0])
                self.assertNotIn('height:', body[0])
                # State-independent geometry: do not reflow the column on selection.
                self.assertFalse(declarations(css, prefix + f':dir({direction}):selected'))
                self.assertFalse(declarations(css, prefix + f':selected:dir({direction})'))
        self.assertNotIn('.nautilus-list-view', t.expand('gtk3.css', t.tokens(accent)))

    def test_gtk3_navigation_does_not_inherit_capsule(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('placessidebar.sidebar row', '.navigation-sidebar > row'):
            for suffix in (':not(:disabled):not(:drop(active))',
                           ':not(:disabled):not(:drop(active)):backdrop',
                           ':not(:disabled):not(:backdrop):not(:drop(active)):hover',
                           ':not(:disabled):not(:backdrop):not(:drop(active)):active',
                           ':not(:disabled):not(:backdrop):not(:drop(active)).has-open-popup'):
                body = '\n'.join(declarations(css, node + ':selected' + suffix))
                self.assertIn('background-image: none;', body)

    def test_legacy_file_views_keep_selection_ink(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('treeview.view', 'iconview.view'):
            for state, role in (('', 'ITEM_SELECTION'), (':focus', 'ITEM_SELECTION'),
                                (':backdrop', 'ITEM_SELECTION_BACKDROP')):
                body = '\n'.join(declarations(css, node + ':selected' + state))
                self.assertIn(f'background-color: {v[role]};', body)
                self.assertIn(f'color: {v["SELECTION"]};', body)
