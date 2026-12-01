"""Shared widget roles, control geometry and interaction states."""
import unittest
from support import declarations, t, SHELL_SOURCE


class WidgetTests(unittest.TestCase):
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
             ('min-width: 18px;', 'min-height: 18px;', 'margin: -9px;', 'border-radius: 99px;')),
            ('scale.vertical:not(.color):not(.fine-tune):not(.marks-before):not(.marks-after) slider',
             ('min-width: 18px;', 'min-height: 18px;', 'margin: -9px;', 'border-radius: 99px;')),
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
                ('levelbar:disabled block:not(.empty)', 'LEVEL'),
                ('levelbar:disabled block.low', 'WARNING'),
                ('levelbar:disabled block.full', 'SUCCESS'),
                ('scale:not(.color):disabled trough', 'TRACK'),
                ('scale:not(.color):disabled highlight', 'LEVEL'),
                ('progressbar:not(.osd):disabled trough', 'BORDER'),
                ('progressbar:disabled trough:not(.empty) progress', 'PROGRESS'),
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

    def test_track_geometry_excludes_special_states(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk3 = t.expand('gtk3.css', v)
        stock = t.gtk4_theme(v['ACCENT'])
        overlay = t.gtk4_override(v['ACCENT'])
        for direction, dimension in (('horizontal', 'height'), ('vertical', 'width')):
            selector = f'scale.{direction}:not(.color):not(:disabled):not(.fine-tune):not(.marks-before):not(.marks-after)'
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

    def test_slider_edge_contrast(self):
        v = t.tokens(t.ACCENTS['peach'])
        for adjacent in ('TRACK', 'LEVEL', 'CONTROL_NEUTRAL'):
            self.assertGreaterEqual(t.contrast(v['DEEP'], v[adjacent]), 3)
        self.assertGreaterEqual(t.contrast(v['TRACK'], v['SURFACE']), 3)
        css = t.expand('gtk3.css', v)
        self.assertIn(f'border-color: {v["DEEP"]};',
                      '\n'.join(declarations(css, 'scale:not(.color):not(:disabled):not(.marks-before):not(.marks-after) slider')))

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

    def test_gtk4_native_accent_scopes(self):
        css = t.gtk4_override('#fb996c')
        for selector, color in (('scale:not(.color)', '#90c970'),
                                ('progressbar', '#90c970'),
                                ('notebook > header > tabs > tab', '#cb96e2')):
            self.assertIn(f'--accent-bg-color: {color};', '\n'.join(declarations(css, selector)))
        self.assertIn('tabbar tabbox:not(.single-tab) tab:selected', css)

    def test_tab_edges_and_running_indicator(self):
        v = t.tokens(t.ACCENTS['peach'])
        gtk = t.expand('gtk3.css', v)
        for offset in ('0 -4px', '0 4px', '-4px 0', '4px 0'):
            self.assertIn(f'box-shadow: inset {offset} {v["TAB"]};', gtk)
        shell = t.expand('shell-extra.css', v)
        self.assertIn(f'background-color: {v["LEVEL"]};', '\n'.join(declarations(shell, '.app-grid-running-dot')))
        self.assertNotIn('.app-well-app-running-dot', shell)

    def test_roles_are_independent_of_user_accents(self):
        for primary in ('#fb996c', '#90aafa', '#cb96e2'):
            values = t.tokens(primary)
            self.assertEqual(values['ACCENT'], primary)
            self.assertEqual(values['SECONDARY_ACCENT'], '#cb96e2')
            for name, color in [('SELECTION', '#ee8dac'), ('LEVEL', '#90c970'),
                                ('PROGRESS', '#90c970'), ('TAB', '#cb96e2')]:
                self.assertEqual(values[name], color)
                self.assertGreaterEqual(t.contrast(color, values['PANEL']), 4.5)
            self.assertGreaterEqual(t.contrast(values['SELECTION'], values['SELECTION_FG']), 4.5)

    def test_stock_gtk4_surface_fallbacks_are_not_in_libadwaita_user_overlay(self):
        files, _ = t.theme_files('#fb996c', SHELL_SOURCE)
        stock = files['gtk-4.0/gtk.css'].decode()
        user = t.gtk4_override('#fb996c')
        for rule in ('window.background {background-color: #181c29;}',
                     'scale.horizontal:not(.color):not(:disabled):not(.fine-tune):not(.marks-before):not(.marks-after) > trough {min-height: 2px;}'):
            self.assertIn(rule, stock)
            self.assertNotIn(rule, user)

    def test_gtk4_action_roles_in_both_layers(self):
        for primary in [*t.ACCENTS.values(), '#7e69dd', '#777777', '#ffffff', '#000000']:
            values = t.tokens(primary)
            files, _ = t.theme_files(primary, SHELL_SOURCE)
            for css in (t.gtk4_override(primary), files['gtk-4.0/gtk.css'].decode()):
                for cls in ('suggested-action', 'default'):
                    self.assertIn(f'button.{cls}:not(.flat):not(.destructive-action):not(:disabled)', css)
                self.assertIn(f'background-color: {primary};\n  border-color: {primary};\n  color: {values["ACCENT_FG"]};', css)
                self.assertIn('background-color: #ee8dac;\n  color: #13161e;', css)
                for state, token in (('hover', 'ACCENT_HOVER'), ('active', 'ACCENT_ACTIVE')):
                    self.assertIn(f':not(:disabled):{state}', css)
                    bg, fg = values[token], values[token + '_FG']
                    self.assertIn(f'background-image: none;\n  background-color: {bg};\n  border-color: {bg};\n  color: {fg};', css)
                    self.assertGreaterEqual(t.contrast(bg, fg), 4.5)
            stock = files['gtk-4.0/gtk.css'].decode()
            self.assertIn(f'@define-color theme_selected_bg_color {values["SELECTION"]};', stock)
            self.assertIn(f'@define-color theme_selected_fg_color {values["SELECTION_FG"]};', stock)

    def test_window_control_edges_and_tab_weight(self):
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
        gtk4 = t.gtk4_override(v['ACCENT'])
        self.assertIn(f'linear-gradient(to top, {v["TAB"]} 4px, transparent 4px)', gtk4)
        self.assertIn(f'background-color: {v["TRACK"]};', '\n'.join(declarations(
            gtk4, 'scale:not(.color):not(:disabled) > trough')))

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
