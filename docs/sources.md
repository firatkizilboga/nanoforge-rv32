# Upstream sources

Reference list assembled on 2026-10-21. Initial source revisions are recorded in
[`sources.lock.json`](../sources.lock.json). Pinning makes the intended source
inputs explicit; it does not establish their build or boot compatibility.

| Project | Source | Role |
| --- | --- | --- |
| NuttX | https://github.com/apache/nuttx | OS, network stack, device drivers |
| NuttX applications | https://github.com/apache/nuttx-apps | NSH and application examples |
| DTC / libfdt | https://github.com/dgibson/dtc | NuttX's required libfdt sources, pinned to v1.7.0 |
| LiteX | https://github.com/enjoy-digital/litex | SoC integration and build framework |
| LiteX boards | https://github.com/litex-hub/litex-boards | Nano 20K platform and target |
| VexRiscv | https://github.com/SpinalHDL/VexRiscv | CPU implementation |
| VexRiscv-SMP data package | https://github.com/litex-hub/pythondata-cpu-vexriscv_smp | CPU sources used by LiteX; includes VexRiscv and SpinalHDL submodules |
| Linux-on-LiteX-VexRiscv | https://github.com/litex-hub/linux-on-litex-vexriscv | Existing Nano 20K CPU/SDRAM integration reference |
| LiteX OpenSBI fork | https://github.com/litex-hub/opensbi | Boot firmware; initial revision follows NuttX's documented 0.8 branch |
| Sipeed examples | https://github.com/sipeed/TangNano-20K-example | Board-specific UART and HDMI references |

## Key reading

- [NuttX VexRiscv-SMP kernel and application build](https://nuttx.apache.org/docs/latest/platforms/risc-v/litex/cores/vexriscv_smp/index.html)
- [NuttX LiteX platform](https://nuttx.apache.org/docs/latest/platforms/risc-v/litex/index.html)
- [NuttX application execution](https://nuttx.apache.org/docs/latest/applications/nsh/running_apps.html)
- [Nano 20K LiteX target](https://github.com/litex-hub/litex-boards/blob/master/litex_boards/targets/sipeed_tang_nano_20k.py)
- [VexRiscv-SMP LiteX wrapper](https://github.com/enjoy-digital/litex/blob/master/litex/soc/cores/cpu/vexriscv_smp/core.py)
- [NuttX SLIP driver](https://github.com/apache/nuttx/blob/master/drivers/net/slip.c)
- [NuttX network stack](https://github.com/apache/nuttx/tree/master/net)
- [SLIPMUX protocol draft](https://datatracker.ietf.org/doc/html/draft-bormann-t2trg-slipmux-03)
- [RIOT serial multiplexing reference](https://github.com/RIOT-OS/RIOT/tree/master/drivers/slipmux)
- [Linux TUN interface](https://www.kernel.org/doc/html/latest/networking/tuntap.html)

Keep each upstream license and attribution with any imported source. Choose a
license for original project work before publishing it.
