# Editing files on the FPGA

The Nano configuration enables the upstream NuttX tiny `vi` as a separate
loadable application. Board initialization mounts writable TMPFS at `/tmp`.
Application binaries and the packaged `hello.py` remain in read-only ROMFS at
`/system/bin`.

After booting the rebuilt kernel and ROMFS, use the USB UART terminal:

```sh
export TERM=vt100
cp /system/bin/hello.py /tmp/hello.py
vi /tmp/hello.py
micropython /tmp/hello.py
```

In `vi`, press `i` to insert text, Escape to return to command mode, then
`:wq` and Enter to save and quit. `:q!` quits without saving. Use `h`, `j`,
`k`, and `l` for movement in command mode; full Vim behavior is not implied.
Use small files: the editor keeps the file in application RAM, while TMPFS
also stores its saved contents in RAM. `/tmp` contents are lost on restart.
Persistent storage on SD/flash remains a separate task.

This is initially a UART editor. The pinned NxTerm implements only limited
VT100 screen controls, so successful UART editing does not prove graphical
editor compatibility. NxTerm needs at least the cursor-positioning and erase
operations used by the editor, as well as the framebuffer and input path,
before a full-screen `vi` session can be accepted on HDMI.
