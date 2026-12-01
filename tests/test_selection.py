"""Selection and navigation states, geometry and scope."""
import re
import unittest
from support import declarations, t


class SelectionTests(unittest.TestCase):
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
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            gtk3 = t.expand('gtk3.css', v)
            for css, rows, tiles in (
                (gtk3, ('row',), ('flowboxchild',)),
                *((css, ('listview:not(.navigation-sidebar) > row',
                          'list:not(.navigation-sidebar) > row'),
                         ('gridview:not(.navigation-sidebar) > child',
                          'flowbox:not(.navigation-sidebar) > flowboxchild'))
                  for css in (t.gtk4_override(accent), t.gtk4_theme(accent))),
            ):
                for node in (*rows, *tiles):
                    selector = node + ':selected:not(:disabled):not(:drop(active))'
                    body = '\n'.join(declarations(css, selector))
                    ink = (v['SELECTION'] if node in rows else
                           '@theme_text_color' if css is gtk3 else 'var(--view-fg-color, #ffffff)')
                    self.assertIn(f'color: {ink};', body)
                    self.assertFalse(declarations(css, selector + ' label link:not(:disabled)'))
                    for state, role in (('', 'ITEM_SELECTION'),
                                        (':not(:backdrop):hover', 'ITEM_SELECTION_HOVER'),
                                        (':not(:backdrop):active', 'ITEM_SELECTION_ACTIVE'),
                                        (':backdrop', 'ITEM_SELECTION_BACKDROP')):
                        state_body = '\n'.join(declarations(css, selector + state))
                        self.assertIn(f'background-color: {v[role]};', state_body)
                        self.assertNotIn('gradient(', state_body)
                    self.assertIn('background-image: none;', body)
                    if css is not gtk3:
                        focused = selector + ':focus:focus-visible:not(:backdrop)'
                        self.assertIn(f'outline-color: {v["FOCUS"]};', '\n'.join(declarations(css, focused)))
                    if node in rows:
                        self.assertIn('box-shadow: none;', body)
                        self.assertNotRegex(body, r'(?:background-size|background-position|padding|margin|border-radius|min-height):')
                        self.assertFalse(declarations(css, selector + ':dir(rtl)'))
                    else:
                        self.assertIn(f'box-shadow: inset 0 0 0 2px {v["SELECTION"]};', body)
                    self.assertIn(f'color: {v["CONTROL_NEUTRAL"]};', '\n'.join(
                        declarations(css, selector + ' label.dim-label:not(:disabled)')))

    def test_files_capsule_geometry_matches_both_gtk4_layers(self):
        prefix = '.nautilus-list-view columnview > listview > row'
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            geometry = None
            for css in (t.gtk4_override(accent), t.gtk4_theme(accent)):
                selector = prefix + ':selected:not(:disabled):not(:drop(active))'
                body = '\n'.join(declarations(css, selector))
                rtl = '\n'.join(declarations(css, selector + ':dir(rtl)'))
                for state, role in (('', 'ITEM_SELECTION'),
                                    (':not(:backdrop):hover', 'ITEM_SELECTION_HOVER'),
                                    (':not(:backdrop):active', 'ITEM_SELECTION_ACTIVE'),
                                    (':backdrop', 'ITEM_SELECTION_BACKDROP')):
                    state_body = '\n'.join(declarations(css, selector + state))
                    self.assertIn('background-color: transparent;', state_body)
                    self.assertIn(f'background-image: {t.item_selection_image(v[role], v["SELECTION"])};', state_body)
                self.assertIn('color: var(--view-fg-color, #ffffff);', body)
                self.assertIn('background-size: 3px 60%, 3px 3px, 3px 3px,', body)
                self.assertIn('background-position: 1px 50%, 1px 20%, 1px 80%, right center,', body)
                self.assertIn('8px center, 8px top, 8px bottom;', body)
                self.assertIn('background-position: calc(100% - 1px) 50%', rtl)
                self.assertIn('calc(100% - 8px) center, calc(100% - 8px) top, calc(100% - 8px) bottom;', rtl)
                self.assertIn('border-radius: 6px;', body)
                self.assertIn('background-repeat: no-repeat;', body)
                self.assertNotRegex(body, r'(?:margin|padding|border-width|min-width|min-height):')
                shape = (body[body.index('  background-size:'):], rtl)
                if geometry is None:
                    geometry = shape
                else:
                    self.assertEqual(shape, geometry)

    def test_capsule_is_only_used_where_a_gutter_is_reserved(self):
        import re
        for name in ('gtk3.css', 'gtk4-vars.css'):
            css = (t.ROOT / 'templates' / name).read_text()
            css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
            for head, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
                if not re.search(r'@ITEM_SELECTION(?:_[A-Z]+)*_IMAGE@', body):
                    continue
                for selector in head.split(','):
                    selector = selector.strip()
                    if selector.startswith('.nautilus-list-view columnview > listview > row'):
                        self.assertEqual(name, 'gtk4-vars.css')
                    else:
                        self.assertTrue(selector.startswith(('.navigation-sidebar > row',
                                                            'placessidebar.sidebar row',
                                                            'stacksidebar list')), selector)
                        self.assertIn(':backdrop', selector)

    def test_app_chooser_inset_is_state_independent(self):
        for css in (t.gtk4_override(t.ACCENTS['peach']), t.gtk4_theme(t.ACCENTS['peach'])):
            selector = 'appchooser listview > row'
            body = '\n'.join(declarations(css, selector))
            for side in ('left', 'right'):
                self.assertIn(f'margin-{side}: 4px;', body)
                self.assertIn(f'padding-{side}: 8px;', body)
            self.assertIn('border-radius: 6px;', body)
            self.assertNotRegex(body, r'(?:height|width|margin-top|margin-bottom|padding-top|padding-bottom):')
            self.assertFalse(declarations(css, selector + ':selected'))
            self.assertFalse(declarations(css, selector + ':focus'))

    def test_rubberband_has_fixed_rose_border_and_translucent_fill(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            for css, fill in ((t.expand('gtk3.css', v), f'alpha({v["SELECTION"]}, 0.20)'),
                              (t.gtk4_override(accent), f'color-mix(in srgb, {v["SELECTION"]} 20%, transparent)'),
                              (t.gtk4_theme(accent), f'color-mix(in srgb, {v["SELECTION"]} 20%, transparent)')):
                body = '\n'.join(declarations(css, 'rubberband'))
                self.assertIn(f'border: 1px solid {v["SELECTION"]};', body)
                self.assertIn(f'background-color: {fill};', body)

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

    def test_legacy_file_views_keep_selection_ink(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('treeview.view', 'iconview.view'):
            for state, role in (('', 'ITEM_SELECTION'), (':focus', 'ITEM_SELECTION'),
                                (':backdrop', 'ITEM_SELECTION_BACKDROP')):
                body = '\n'.join(declarations(css, node + ':selected' + state))
                self.assertIn(f'background-color: {v[role]};', body)
                self.assertIn(f'color: {v["SELECTION"]};', body)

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
            self.assertTrue(selectors)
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

    def test_active_navigation_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('placessidebar.sidebar row', '.navigation-sidebar > row'):
            for child in ('label', 'image'):
                selector = node + ':selected:not(:disabled):not(:drop(active)) ' + child
                self.assertIn(f'color: {v["SELECTION_FG"]};', '\n'.join(declarations(css, selector)))
            for suffix in (':not(:disabled):not(:drop(active))',
                           ':not(:disabled):not(:backdrop):not(:drop(active)):hover',
                           ':not(:disabled):not(:backdrop):not(:drop(active)):active',
                           ':not(:disabled):not(:backdrop):not(:drop(active)).has-open-popup'):
                body = '\n'.join(declarations(css, node + ':selected' + suffix))
                self.assertIn('background-image: none;', body)

    def test_legacy_gtk4_view_selection(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            for css in (t.gtk4_override(accent), t.gtk4_theme(accent)):
                for node in ('treeview.view', 'iconview.view'):
                    selector = node + ':selected:not(:disabled):not(:drop(active))'
                    body = '\n'.join(declarations(css, selector))
                    self.assertIn(f'background-color: {v["ITEM_SELECTION"]};', body)
                    self.assertIn(f'color: {v["SELECTION"]};', body)
                    focus = selector + ':focus:focus-visible:not(:backdrop)'
                    self.assertIn(f'outline-color: {v["FOCUS"]};',
                                  '\n'.join(declarations(css, focus)))

    def test_gtk3_compact_rows_retain_native_spacing_and_focus(self):
        css = t.expand('gtk3.css', t.tokens(t.ACCENTS['peach']))
        for direction in ('ltr', 'rtl'):
            selector = f'list:not(.navigation-sidebar) > row:dir({direction})'
            self.assertFalse(declarations(css, selector))
            self.assertFalse(declarations(css, selector + ':selected'))
        focused = 'row:selected:not(:disabled):not(:drop(active)):focus:not(:backdrop)'
        body = '\n'.join(declarations(css, focused))
        self.assertIn('outline-color: #45bde7;', body)
        self.assertNotIn('outline-style: none;', body)
        self.assertNotIn('background-image:', body)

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

    def test_legacy_cell_selection_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        css = t.expand('gtk3.css', v)
        for node in ('treeview.view', 'iconview.view'):
            for state, role in (('hover', 'ITEM_SELECTION_HOVER'), ('active', 'ITEM_SELECTION_ACTIVE')):
                selector = node + ':selected:not(:disabled):not(:drop(active)):not(:backdrop):' + state
                self.assertIn(f'background-color: {v[role]};', '\n'.join(declarations(css, selector)))
