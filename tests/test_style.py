"""Palette, generated styles and shared control invariants."""
import math
import re
import unittest
from support import t, declarations, SHELL_SOURCE
import ashtadala_colors as p


class StyleTests(unittest.TestCase):
    def test_octagon(self):
        self.assertEqual(list(p.HUES.values()), list(range(0, 360, 45)))
        self.assertEqual(len(set(p.ACCENTS.values())), 8)
        self.assertEqual(list(p.ACCENTS.values()), [
            '#ee8dac', '#fb996c', '#ddb63e', '#90c970',
            '#3bc9b2', '#45bde7', '#90aafa', '#cb96e2',
        ])
        for name, h in p.HUES.items():
            weight = ((1 + math.sin(math.radians(h))) / 2)**3
            L, C, H = p.accent_coordinates(h)
            self.assertAlmostEqual(L, .75 + .04*weight)
            self.assertAlmostEqual(C, .12 + .02*weight)
            self.assertEqual(H, h)
            self.assertEqual(p.ACCENTS[name], p.oklch(L, C, H))
            self.assertGreaterEqual(t.contrast(p.ACCENTS[name], t.PALETTE['BG']), 7.0)
            self.assertGreaterEqual(t.contrast(p.ACCENTS[name], t.PALETTE['HOVER']), 4.5)
            self.assertGreaterEqual(t.contrast(p.ACCENTS[name], t.accent_foreground(p.ACCENTS[name])), 4.5)
        with self.assertRaises(ValueError):
            p.resolve('magenta')
        with self.assertRaises(ValueError):
            p.oklch(.75, .13, 270)

    def test_surface_ramp(self):
        for role, step, chroma in [('DEEP', -1, .018), ('BG', 0, .025), ('PANEL', 1, .040), ('SURFACE', 2, .041), ('HOVER', 3, .043), ('BORDER', 6, .064)]:
            self.assertEqual(t.PALETTE[role], p.oklch(.23 + .03*step, chroma, 270))

    def test_accent_state_contrast(self):
        for r in range(0, 256, 17):
            for g in range(0, 256, 17):
                for b in range(0, 256, 17):
                    v = t.tokens(f'#{r:02x}{g:02x}{b:02x}')
                    for role in ('ACCENT', 'SPLIT'):
                        for state in ('', '_HOVER', '_ACTIVE'):
                            self.assertGreaterEqual(t.contrast(v[role + state], v[role + '_FG']), 4.5)
        for key in ('BG', 'DEEP', 'PANEL', 'SURFACE', 'HOVER'):
            self.assertGreaterEqual(t.contrast(t.PALETTE[key], '#ffffff'), 7.0)

    def test_material_hierarchy(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertLess(t.relative_luminance(v['PANEL']), t.relative_luminance(v['POPUP']))
            self.assertLess(t.relative_luminance(v['POPUP']), t.relative_luminance(v['SURFACE']))
            self.assertLess(t.contrast(v['PANEL'], v['POPUP']), 1.10)
            for k in ('BG', 'PANEL', 'SURFACE', 'POPUP'):
                for fg in ('#ffffff', v['LINK'], v['FOCUS'], v['SUCCESS'], v['ERROR']):
                    self.assertGreaterEqual(t.contrast(v[k], fg), 4.5)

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

    def test_shell_switches_match_gtk_states(self):
        for accent in (*t.ACCENTS.values(), '#777777', '#000000', '#ffffff'):
            v = t.tokens(accent)
            self.assertEqual(v['SWITCH_HANDLE'], '#ffffff')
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

    def test_switch_states_share_ink_and_fill(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            self.assertEqual(v['SWITCH_HANDLE'], '#ffffff')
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
                handle = '\n'.join(declarations(css, 'switch:not(:disabled)' + join + 'slider'))
                self.assertIn('background-color: #ffffff;', handle)
                self.assertIn('background-image: none;', handle)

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

    def test_shell_sliders_share_levels_outside_quick_settings(self):
        for accent in (*t.ACCENTS.values(), '#222226'):
            v = t.tokens(accent)
            css = t.expand('shell-extra.css', v)
            body = declarations(css, '.slider')
            self.assertEqual(body, declarations(css, '.quick-settings .slider'))
            self.assertIn(f'-barlevel-active-background-color: {v["LEVEL"]};', '\n'.join(body))
            self.assertIn('-barlevel-height: 4px;', '\n'.join(body))

    def test_selected_list_focus_strokes_only_the_blue_surface(self):
        from support import declarations
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            v = t.tokens(accent)
            for css in (t.gtk4_override(accent), t.gtk4_theme(accent)):
                for node in ('.nautilus-list-view columnview > listview > row',):
                    selected = node + ':selected:not(:disabled):not(:drop(active))'
                    focused = selected + ':focus:focus-visible:not(:backdrop)'
                    normal = '\n'.join(declarations(css, selected))
                    self.assertIn('background-image: ' + t.item_selection_image(
                        v['ITEM_SELECTION'], v['SELECTION']) + ';', normal)
                    self.assertNotIn('outline-style: none;', normal)
                    body = '\n'.join(declarations(css, focused))
                    self.assertIn('outline-style: none;', body)
                    self.assertIn('background-size: calc(100% - 20px) calc(100% - 4px),', body)
                    self.assertIn('background-position: 14px center, 10px center, calc(100% - 2px) center,', body)
                    self.assertIn('1px 50%, 1px 20%, 1px 80%, right center,', body)
                    rtl = '\n'.join(declarations(css, focused + ':dir(rtl)'))
                    self.assertIn('calc(100% - 14px) center, calc(100% - 10px) center, 2px center,', rtl)
                    self.assertIn('calc(100% - 1px) 50%, calc(100% - 1px) 20%, calc(100% - 1px) 80%, left center,', rtl)
                    for suffix, role in (('', 'ITEM_SELECTION'), (':hover', 'ITEM_SELECTION_HOVER'),
                                         (':active', 'ITEM_SELECTION_ACTIVE')):
                        image = t.item_selection_focus_image(v[role], v['SELECTION'], v['FOCUS'])
                        self.assertTrue(image.endswith(t.item_selection_image(v['FOCUS'], v['SELECTION'])))
                        self.assertIn('background-image: ' + image + ';', '\n'.join(declarations(css, focused + suffix)))
                    popup = focused.replace(' > row:', ' > row.activatable:') + '.has-open-popup'
                    self.assertIn('background-image: ' + t.item_selection_focus_image(
                        v['ITEM_SELECTION_HOVER'], v['SELECTION'], v['FOCUS']) + ';', '\n'.join(declarations(css, popup)))
                    self.assertNotRegex(body, r'(?:margin|padding|min-height|border-width):')
                for node in ('listview:not(.navigation-sidebar) > row', 'list:not(.navigation-sidebar) > row',
                             '.navigation-sidebar > row', 'gridview:not(.navigation-sidebar) > child',
                             'flowbox:not(.navigation-sidebar) > flowboxchild'):
                    for suffix in (':selected:not(:disabled):not(:drop(active)):focus:focus-visible:not(:backdrop)',
                                   ':selected:focus:focus-visible:not(:disabled):not(:backdrop):not(:drop(active))'):
                        self.assertNotIn('outline-style: none;', '\n'.join(declarations(css, node + suffix)))


    def test_all_theme_variants_generate(self):
        for accent in (*t.ACCENTS.values(), '#000000', '#ffffff', '#808080'):
            with self.subTest(accent=accent):
                files, _ = t.theme_files(accent, SHELL_SOURCE)
                for version in (3, 4):
                    css = files[f'gtk-{version}.0/gtk.css']
                    self.assertEqual(css, files[f'gtk-{version}.0/gtk-dark.css'])
                for css in (files['gtk-3.0/gtk.css'].decode(),
                            files['gtk-4.0/gtk.css'].decode(),
                            files['gnome-shell/gnome-shell.css'].decode(),
                            t.gtk4_override(accent)):
                    self.assertNotRegex(css, r'@[A-Z_]+@')
                    self.assertEqual(css.count('{'), css.count('}'))
                overlay = t.gtk4_override(accent)
                self.assertIn('@media (prefers-color-scheme: dark) and (prefers-contrast: no-preference)', overlay)
                self.assertNotIn('@define-color', overlay)
