# Native accent hook

GNOME Shell 51 hard-codes `#6f8396` as its slate accent. The hook replaces that color through `cogl_color_from_string()` using `LD_PRELOAD`.

The installer builds `libaccent-hook.so` and adds a user-systemd drop-in for `org.gnome.Shell@user.service`. System libraries are not patched. Run `./uninstall.sh` from the project root to remove the hook and theme, then log out and back in.

Technique based on [saturation_gnome-wayland](https://github.com/ajirezk/saturation_gnome-wayland).
