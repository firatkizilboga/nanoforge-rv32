# Development environment

## Status

The original 12 upstream checkouts, their required submodules, and the Python
dependencies passed verification after the user ran the setup helper in a normal
terminal. The isolated `.venv` uses Python 3.10.4. A thirteenth source dependency,
DTC/libfdt 1.7.0, is now pinned for NuttX and still needs fetching.

Host tools were subsequently installed from the user's normal terminal and
passed their checks. An upstream BIOS and a cached-CPU FPGA bitstream have
been built; see [bitstream results](bitstream.md). Reference OpenSBI also builds,
and reference NuttX configuration resolves; its kernel build needs the new
libfdt checkout. See [reference software builds](reference-build.md).
No custom RTL, upstream OS patches,
FPGA programming, or host routing changes have been made.

The agent session still cannot resolve GitHub/Maven hosts, including after the
reported restart. CPU generation for the intended compressed-instruction
variant fails while fetching sbt dependencies. The local cached-CPU build does
not need those downloads. The workspace also protects the root `.git` path.

## Fetch sources and install Python packages

From a regular terminal with GitHub and PyPI access:

```sh
cd /Users/firatkizilboga/chip
python3 tools/setup_environment.py
source .venv/bin/activate
python3 tools/setup_environment.py --check
```

The helper fetches the exact commits in `sources.lock.json`, including the
CPU's VexRiscv/SpinalHDL submodules and the picolibc submodule. Upstream source
packages are installed in editable mode in the local virtual environment.
Ordinary Python dependency resolution is not yet fully locked.

The initial baseline is NuttX/apps 13.1.0 and LiteX ecosystem 2026.08, with
explicit snapshots for auxiliary packages. OpenSBI starts at the fork/revision
matching NuttX's documented 0.8 branch. This is a source baseline to validate,
not a claim that the complete combination builds or boots.

```text
os/
  nuttx/                                OS and networking sources
  apps/                                 NSH and applications
third_party/
  migen/
  litex/
  litex-boards/
  litedram/
  litesdcard/
  litespi/
  pythondata-cpu-vexriscv-smp/            CPU data and upstream HDL submodules
  pythondata-software-compiler_rt/
  pythondata-software-picolibc/
  opensbi/
```

`python3 tools/setup_environment.py --sources-only` downloads only the source
checkouts. The helper refuses to switch an existing checkout to a different
commit or remote. Existing source changes are preserved. Dependency checkout
directories are ignored by the parent project; the manifest records their
origins and revisions. Track future OS modifications in a fork or patch series.

## Host build tools

To install or check the tools from a regular terminal:

```sh
python3 tools/setup_toolchains.py
source tools/activate.sh
python3 tools/setup_toolchains.py --check
```

The helper installs GNU Make and OpenJDK 17 through Homebrew. It downloads and
verifies the archives listed in `toolchains.lock.json` into the project:

| Package | Version | Location |
| --- | --- | --- |
| xPack RISC-V GCC/binutils | 14.2.0-3 | `toolchains/riscv` |
| OSS CAD Suite | 2026-10-21 | `toolchains/oss-cad-suite` |
| sbt launcher | 1.10.0, matching the CPU submodules | `toolchains/sbt` |

The three archives total about 906 MB, plus the Homebrew packages and extraction
space. Cached downloads stay in `downloads/`. No shell startup files are edited.
The activation script selects JDK 17, GNU Make 4.4.1 (rather than Apple's
Make 3.81), and the project tools while keeping `.venv` Python first on PATH.

OSS CAD Suite supplies Yosys, nextpnr, Apicula's `gowin_pack`, openFPGALoader,
and Verilator. The intended FPGA backend is LiteX's `apicula` backend. Installing
these tools does not establish synthesis/timing correctness for our design.
The proprietary Gowin suite is not installed by this helper.

The check runs tool version probes and a temporary RV32IMAC/ILP32 compiler probe,
verifies the resulting ELF format, and checks the matching libgcc path. It does
not build the CPU, OpenSBI, or NuttX. sbt resolves its Java/Scala dependencies
when CPU generation is first run.

### Installed tools and later dependencies

The host is Apple Silicon macOS. Python, Git, `gh`, CMake 4.4.0, Ninja 1.13.2,
DTC 1.8.1, and QEMU 11.0.2 were found. Apple's bundled GNU Make is 3.81.

The RISC-V compiler, modern GNU Make, openFPGALoader, JDK/sbt launcher, and
Yosys/nextpnr/Apicula are now installed. The selected CPU's Scala dependencies
remain uncached. A ROM filesystem image tool may be needed later if userspace
uses a RAMdisk.

The source/Python helper only reports host tools. The separate toolchain helper
above installs the compiler, FPGA suite, GNU Make, JDK, and sbt. A ROM filesystem
image tool remains a later dependency if the selected userspace build uses it.

After fetching sources, useful entry points are `os/nuttx/net/`,
`os/nuttx/drivers/net/slip.c`, `os/apps/nshlib/`, and
`third_party/litex/litex/soc/cores/cpu/vexriscv_smp/core.py`.
